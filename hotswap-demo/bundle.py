"""Signed bundles for the field-update demo.

The cache in this repository signs shared programs with HMAC and a secret
that every machine holds (`RATTLE_TYPES_CACHE_KEY`). A field device must not
hold the signing key, so this demo uses Ed25519: the publisher keeps the
private key, the device holds only the public key.

Needs the `cryptography` package, or OpenSSL 3 with Ed25519.
"""
import hashlib, json, os, shutil, subprocess, tempfile

FORMAT = "baby-hotswap-1"
FUNC = "reduced"
SYMBOL = "reduced_reduced"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical(manifest):
    return json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()


def signed_bytes(manifest, binary):
    """What the signature covers: the manifest and the binary, both hashed."""
    return b"baby-hotswap-1\0" + hashlib.sha256(canonical(manifest)).digest() + hashlib.sha256(binary).digest()


def _cryptography():
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
        from cryptography.hazmat.primitives import serialization
        return Ed25519PrivateKey, Ed25519PublicKey, serialization
    except ImportError:
        return None


def generate_keys(private_path, public_path):
    os.makedirs(os.path.dirname(private_path) or ".", exist_ok=True)
    mods = _cryptography()
    if mods:
        Ed25519PrivateKey, _, serialization = mods
        key = Ed25519PrivateKey.generate()
        with open(private_path, "wb") as f:
            f.write(key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption()))
        with open(public_path, "wb") as f:
            f.write(key.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo))
        return
    subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", private_path],
                   check=True, capture_output=True)
    subprocess.run(["openssl", "pkey", "-in", private_path, "-pubout", "-out", public_path],
                   check=True, capture_output=True)


def sign(private_path, payload):
    mods = _cryptography()
    if mods:
        _, _, serialization = mods
        with open(private_path, "rb") as f:
            key = serialization.load_pem_private_key(f.read(), password=None)
        return key.sign(payload)
    with tempfile.TemporaryDirectory() as d:
        src, sig = os.path.join(d, "payload"), os.path.join(d, "sig")
        with open(src, "wb") as f:
            f.write(payload)
        subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", private_path, "-rawin",
                        "-in", src, "-out", sig], check=True, capture_output=True)
        with open(sig, "rb") as f:
            return f.read()


def verify(public_path, payload, signature):
    mods = _cryptography()
    if mods:
        _, _, serialization = mods
        with open(public_path, "rb") as f:
            key = serialization.load_pem_public_key(f.read())
        try:
            key.verify(signature, payload)
            return True
        except Exception:
            return False
    with tempfile.TemporaryDirectory() as d:
        src, sig = os.path.join(d, "payload"), os.path.join(d, "sig")
        with open(src, "wb") as f:
            f.write(payload)
        with open(sig, "wb") as f:
            f.write(signature)
        p = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", public_path,
                            "-rawin", "-in", src, "-sigfile", sig], capture_output=True)
        return p.returncode == 0


def write_bundle(out_dir, source_path, binary_path, manifest, private_path):
    os.makedirs(out_dir, exist_ok=True)
    shutil.copy(source_path, os.path.join(out_dir, "reduced.py"))
    shutil.copy(binary_path, os.path.join(out_dir, "reduced.so"))
    with open(os.path.join(out_dir, "reduced.so"), "rb") as f:
        binary = f.read()
    with open(os.path.join(out_dir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
        f.write("\n")
    sig = sign(private_path, signed_bytes(manifest, binary))
    with open(os.path.join(out_dir, "manifest.sig"), "wb") as f:
        f.write(sig)


def read_bundle(path):
    with open(os.path.join(path, "manifest.json")) as f:
        manifest = json.load(f)
    with open(os.path.join(path, "reduced.so"), "rb") as f:
        binary = f.read()
    with open(os.path.join(path, "manifest.sig"), "rb") as f:
        signature = f.read()
    source = None
    src_path = os.path.join(path, "reduced.py")
    if os.path.exists(src_path):
        with open(src_path, "rb") as f:
            source = f.read()
    return manifest, binary, signature, source
