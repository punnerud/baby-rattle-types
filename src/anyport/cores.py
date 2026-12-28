"""baby build --cores: a loop whose turns can be done in any order is split over the cores of the machine.

    A loop is split only if this is known of it:
    - it counts: `i` goes from a first number to a last one by the same step, and nothing else in the loop sets it;
    - every other variable that it sets is either a sum, or is set in each turn before it is read;
    - a sum is `x = x + e` or `x = (x + e) % m` with e never negative, nothing else reads x, and x is not negative before the loop (and below m);
    - a list that it stores into is touched only at one place in each turn, `xs[i]` or `xs[i + 1]`, and the length of it;
    - it calls nothing that stores into a list, and is left only at its end.
    Then each core adds up its own turns from 0, and the sums of the cores are added. No sum of a part is larger than the whole one, so what fits the
    whole fits a part. The numbers are whole numbers, so the order of adding changes nothing.

    Two lists of the caller may be the same memory. That is looked at when the function is called, and then one core does it all.

    How long a turn takes is not known here. The program finds out: it does some turns by itself first, and takes other cores only if much is left.
    The threads are those of POSIX, or of Windows itself. BABY_CORES=n says how many cores it may take, and 1 is none beside its own.
"""
from shared import tree as T

FAR = 2 ** 62

RUNTIME = r"""
#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
typedef volatile LONG64 baby_count;
typedef HANDLE baby_thread;
#define BABY_HELP DWORD WINAPI baby_help(LPVOID p)
static int64_t baby_take(baby_count *n, int64_t some) { return InterlockedExchangeAdd64(n, some); }
static int64_t baby_now(void) { LARGE_INTEGER t, f; QueryPerformanceCounter(&t); QueryPerformanceFrequency(&f); return (int64_t)((double)t.QuadPart * 1e9 / (double)f.QuadPart); }
static long baby_online(void) { SYSTEM_INFO i; GetSystemInfo(&i); return (long)i.dwNumberOfProcessors; }
static bool baby_start(baby_thread *t, LPTHREAD_START_ROUTINE f, void *p) { return (*t = CreateThread(NULL, (SIZE_T)8 << 20, f, p, STACK_SIZE_PARAM_IS_A_RESERVATION, NULL)) != NULL; }
static void baby_wait(baby_thread t) { WaitForSingleObject(t, INFINITE); CloseHandle(t); }
#else
#include <pthread.h>
#include <stdatomic.h>
#include <time.h>
#include <unistd.h>
typedef _Atomic int64_t baby_count;
typedef pthread_t baby_thread;
#define BABY_HELP void *baby_help(void *p)
static int64_t baby_take(baby_count *n, int64_t some) { return atomic_fetch_add(n, some); }
static int64_t baby_now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec; }
static long baby_online(void) { return sysconf(_SC_NPROCESSORS_ONLN); }
static bool baby_start(baby_thread *t, void *(*f)(void *), void *p) {
    pthread_attr_t how;
    if (pthread_attr_init(&how)) return false;
    bool ok = !pthread_attr_setstacksize(&how, (size_t)8 << 20) && !pthread_create(t, &how, f, p);
    pthread_attr_destroy(&how);
    return ok;
}
static void baby_wait(baby_thread t) { pthread_join(t, NULL); }
#endif
typedef struct { void (*turns)(const void *, int64_t, int64_t, void *); const void *all; int64_t total, step; baby_count next; } baby_job;
typedef struct { baby_job *job; void *mine; } baby_hand;
static _Thread_local bool baby_inside;
static BABY_HELP {
    baby_hand *h = p;
    baby_job *j = h->job;
    baby_inside = true;
    for (int64_t from; (from = baby_take(&j->next, j->step)) < j->total;)
        j->turns(j->all, from, j->total - from < j->step ? j->total - from : j->step, h->mine);
    return 0;
}
static int64_t baby_how_many(void) {
#if defined(_WIN32)
    char s[32];                                                // what another part of the program set may not be in this one's getenv
    DWORD got = GetEnvironmentVariableA("BABY_CORES", s, sizeof s);
    bool said = got > 0 && got < sizeof s;
#else
    const char *s = getenv("BABY_CORES");
    bool said = s && *s;
#endif
    long n = said ? strtol(s, NULL, 10) : baby_online();
    return n < 1 ? 1 : n > 64 ? 64 : n;
}
// All turns, by this core or by several. `mine` is what comes of them, `size` its bytes, and `join` adds one to another.
static void baby_split(void (*turns)(const void *, int64_t, int64_t, void *), const void *all, int64_t total, void *mine, size_t size, void (*join)(void *, const void *), bool alone) {
    int64_t from = 0;
    int64_t cores = alone || baby_inside || total < 2 ? 1 : baby_how_many();
#ifndef BABY_EAGER
    int64_t left = 0;
    if (total <= 512) cores = cores > 1 && total >= 2 * cores ? cores : 1;
    for (int64_t some = total <= 512 ? 1 : 128; cores > 1 && from < total; some *= 2) {      // how long does a turn take?
        int64_t now = total - from < some ? total - from : some, begun = baby_now();
        turns(all, from, now, mine);
        from += now;
        if ((begun = baby_now() - begun) < 20000) continue;
        left = (int64_t)((double)begun / (double)now * (double)(total - from));
        break;
    }
    if (left < 300000) cores = 1;                              // nanoseconds: to wake the others takes some of it
    else if (cores > left / 100000) cores = left / 100000;
#endif
    if (cores > 1 && from < total) {
        size_t room = (size + 255) / 128 * 128;                // no two cores write near each other
        char *sums = calloc((size_t)cores, room);
        if (sums) {
            baby_job job = {turns, all, total, (total - from) / (cores * 16) + 1, from};
            baby_hand hands[64];
            baby_thread who[64];
            bool there[64] = {false};
            for (int64_t k = 0; k < cores; k++) hands[k] = (baby_hand){&job, sums + (size_t)k * room};
            for (int64_t k = 1; k < cores; k++) there[k] = baby_start(&who[k], baby_help, &hands[k]);
            baby_help(&hands[0]);                              // this core works too, and alone if there are no others
            baby_inside = false;
            for (int64_t k = 0; k < cores; k++) {
                if (there[k]) baby_wait(who[k]);
                if (there[k] || !k) join(mine, hands[k].mine);
            }
            free(sums);
            return;
        }
    }
    if (from < total) turns(all, from, total - from, mine);
}
"""


def spelled(body):
    """`x += e` as `x = x + e`, so that there is one kind of store."""
    from dataclasses import replace
    out = []
    for s in body:
        if isinstance(s, T.Aug):
            s = T.Assign((s.target,), T.Op(s.op, s.target, s.e, at=s.at), at=s.at)
        elif isinstance(s, T.If):
            s = replace(s, then=spelled(s.then), orelse=spelled(s.orelse))
        elif isinstance(s, (T.While, T.For)):
            s = replace(s, body=spelled(s.body), orelse=spelled(s.orelse))
        out.append(s)
    return type(body)(out)


def named(x, name=None):
    return [n.id for n in T.walk(x) if isinstance(n, T.Name) and name in (None, n.id)]


class Plan:
    """How a loop is split: `sums` {variable: m, or None for a sum without a remainder}, `own` the variables of one turn, `kept` those of them that the last turn leaves behind,
    `lists` the ones that it stores into."""

    def __init__(self, sums, own, kept, lists):
        self.sums, self.own, self.kept, self.lists = sums, own, kept, lists


class No(Exception):
    pass


def until(c):
    """(i, "le" or "lt", e) if the condition is `i <= e` or `i < e`, whichever way round it is written."""
    from . import machine
    c, turned = machine.peel(c), False
    while isinstance(c, T.Un) and c.op == "not":
        c, turned = machine.peel(c.e), not turned
    if not isinstance(c, T.Cmp) or len(c.ops) != 1:
        return None
    a, op, b = c.first, c.ops[0], c.rest[0]
    if turned:
        op = {"gt": "le", "ge": "lt", "le": "gt", "lt": "ge"}.get(op)
    if op in ("gt", "ge"):
        a, op, b = b, {"gt": "lt", "ge": "le"}[op], a
    return (machine.peel(a), op, b) if op in ("le", "lt") and isinstance(machine.peel(a), T.Name) else None


def plan(f, loop, env, at, turns, counter, step=None):
    """A Plan for the loop, whose counting variable is `counter`, which `step` moves, or None. `env`: the ranges before it, `at`: at its head."""
    try:
        return _plan(f, loop, env, at, turns, counter, step)
    except No:
        return None


def _plan(f, loop, env, at, turns, counter, step):
    from . import machine
    stores, lists = {}, {}                                     # {variable: the statements that set it}, {list: the place in it that a turn stores into}

    def place(x):
        """`i`, or `i` and a number; None for any other place in a list."""
        x = machine.peel(x)
        if isinstance(x, T.Op) and x.op in ("add", "sub"):
            l, r = machine.peel(x.l), machine.peel(x.r)
            if x.op == "add" and isinstance(l, T.Const):
                l, r = r, l
            return (r.v if x.op == "add" else -r.v) if isinstance(l, T.Name) and l.id == counter and isinstance(r, T.Const) and type(r.v) is int else None
        return 0 if isinstance(x, T.Name) and x.id == counter else None

    def look(body, deep):
        for s in body:
            if isinstance(s, T.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], T.Name):
                stores.setdefault(s.targets[0].id, []).append(s)
            elif isinstance(s, T.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], T.Item) and isinstance(xs := machine.bare(s.targets[0].seq), T.Name) and xs.id in f.items:
                lists[xs.id] = place(s.targets[0].i)
            elif isinstance(s, T.If):
                look(s.then, deep)
                look(s.orelse, deep)
            elif isinstance(s, (T.While, T.For)) and not s.orelse and not isinstance(s, T.For) or isinstance(s, T.For) and not s.orelse and isinstance(s.target, T.Name):
                if isinstance(s, T.For):
                    stores.setdefault(s.target.id, []).append(s)
                look(s.body, True)
            elif not (deep and isinstance(s, (T.Break, T.Continue))):
                raise No
    look(loop.body, False)
    for n in T.walk(loop):
        if isinstance(n, T.Call) and f.program.changes(n.fn):
            raise No
    for xs, at_ in lists.items():                              # every time that it is named, it is that place or the length
        here = sum(isinstance(n, T.Item) and isinstance(y := machine.bare(n.seq), T.Name) and y.id == xs and place(n.i) == at_
                   or isinstance(n, T.Prim) and n.op == "len" and isinstance(y := machine.bare(n.args[0]), T.Name) and y.id == xs for n in T.walk(loop))
        if at_ is None or here != len(named(loop, xs)):
            raise No
    if isinstance(loop, T.For) and counter in stores or isinstance(loop, T.While) and stores.get(counter) != [step]:
        raise No
    sums = {}
    for x, some in stores.items():
        if x == counter or any(isinstance(s, T.For) for s in some):
            continue
        got = [summed(s) for s in some]
        if None in got or len(named(loop, x)) != sum(1 + len(named(s.e, x)) for s in some) or type(env.get(x)) is not tuple or env[x][0] < 0:
            continue
        m = got[0][0]
        if any(g[0] != m for g in got):
            continue
        ok, most = True, 0
        for s, (_, room) in zip(some, got):
            by = f.adds.get(id(s))
            ok = ok and by is not None and by[0] >= 0 and by[1] < FAR
            if not ok:
                break
            most += by[1]
            if m is not None and room is not None and m - 1 + by[1] > room:
                ok = False                                     # it could go round
        if not ok or m is not None and (env[x][1] >= m or m > FAR):
            continue
        if m is None and any(room is not None for _, room in got):
            nested = any(s in list(T.walk(n.body)) for n in T.walk(loop.body) if isinstance(n, (T.While, T.For)) for s in some)
            if nested or turns is None or env[x][1] + turns * most > min(room for _, room in got if room is not None):
                continue
        elif m is None and at[x][1] >= FAR:
            continue
        sums[x] = m
    own = set(stores) - set(sums) - {counter}

    def reads(e, have):
        if any(x in own and x not in have for x in named(e)):
            raise No                                           # it reads what the turn before left

    def flow(body, have):
        for s in body:
            if isinstance(s, T.Assign) and isinstance(s.targets[0], T.Item):
                reads((s.e, s.targets[0].i), have)
            elif isinstance(s, T.Assign):
                reads(s.e, have)
                have = have | {s.targets[0].id}
            elif isinstance(s, T.If):
                reads(s.c, have)
                have = flow(s.then, have) & flow(s.orelse, have)
            elif isinstance(s, T.While):
                reads(s.c, have)
                flow(s.body, have)
            elif isinstance(s, T.For):
                reads(s.seq, have)
                flow(s.body, have | {s.target.id})
        return have
    sure = flow(loop.body, set())
    for x in own - sure:                                       # what a turn may leave as it was: only if nobody asks for it afterwards
        outside = len(named(f.tree.body, x)) - len(named(loop, x))
        written = sum(isinstance(t, T.Name) and t.id == x for n in T.walk(f.tree.body) if isinstance(n, (T.Assign, T.For)) for t in (n.targets if isinstance(n, T.Assign) else (n.target,)))
        if outside != written - len(stores[x]):
            raise No
    if any(f.kept.get(x) in ("i128", "u128", None) for x in {*sums, *own, counter}):
        raise No
    return Plan(sums, own, own & sure, sorted(lists)) if sums or lists else None


def summed(s):
    """(m or None, the largest number of the width that the sum could go round, or None) if this is `x = x + e` or `x = (x + e) % m`; None otherwise."""
    total = added(s)
    return total and (total[0], total[1])


def added(s):
    """(m or None, room or None, e)"""
    from . import machine
    x, got, room = s.targets[0].id, machine.remainder(s.e), None
    total = got[1] if got else machine.peel(s.e)
    while isinstance(total, T.Wrap):
        hi = machine.lower.limits(("int", total.bits, total.signed))[1]
        room, total = hi if room is None else min(hi, room), machine.peel(total.e)
    if not isinstance(total, T.Op) or total.op != "add":
        return None
    me = lambda y: isinstance(y, T.Name) and y.id == x
    l, r = total.l, total.r
    if me(machine.peel(r)):
        l, r = r, l
    if not me(machine.peel(l)) or named(r, x):
        return None
    return got[2].v if got else None, room, r


def write(f, p, loop, inner, pad, first, last, step, counter, gets=None):
    """The lines in place of the loop. What each core does goes before the function. `first`, `last`: where it counts from and to, as int64_t in C; `step`:
    by how much. `gets`: (type, name) of the hidden counter of a loop over a range, whose variable is set at the start of each turn."""
    w, tag = f.w, f"{f.program.internal(f.unit.name)}{len(f.splits) + 1}"
    w.cores = True
    ids = sorted({x for x in named(loop)} | {counter} | p.own | set(p.sums))
    lists = [x for x in ids if x in f.items]
    plain = [x for x in ids if x not in f.items]
    ctype = lambda x: w.type(f.kept[x])
    wide = lambda x: "int64_t" if p.sums[x] is not None else ctype(x)
    n = f.name
    fixed = lambda x: "" if x in f.changed else "const "
    all_ = [f"    {fixed(x)}{w.type(f.items[x][0])} *{n(x)}; int32_t {n(x)}n;" for x in lists] + [f"    {ctype(x)} {n(x)};" for x in plain]
    out = ["", f"struct baby_all_{tag} {{", *all_, "    int64_t baby_first, baby_total;", "};"]
    out += [f"struct baby_mine_{tag} {{", *[f"    {wide(x)} {n(x)};" for x in sorted(p.sums)], *[f"    {ctype(x)} {n(x)};" for x in sorted(p.kept)], "    bool baby_end;", "};"]
    out += [f"static void baby_join_{tag}(void *p, const void *q) {{", f"    struct baby_mine_{tag} *a = p;", f"    const struct baby_mine_{tag} *b = q;"]
    for x, m in sorted(p.sums.items()):
        out.append(f"    a->{n(x)} = (a->{n(x)} + b->{n(x)}){f' % INT64_C({m})' if m is not None else ''};")
    out += ["    if (b->baby_end) {", *[f"        a->{n(x)} = b->{n(x)};" for x in sorted(p.kept)], "        a->baby_end = true;", "    }", "}"]
    out += [f"static void baby_turns_{tag}(const void *p, int64_t baby_from, int64_t baby_count, void *q) {{", f"    const struct baby_all_{tag} *baby_in = p;"]
    out += [x for y in lists for x in (f"    {fixed(y)}{w.type(f.items[y][0])} *const {n(y)} = baby_in->{n(y)};", f"    const int32_t {n(y)}n = baby_in->{n(y)}n;")]
    out += [f"    {ctype(x)} {n(x)} = {'0' if x in p.sums else f'baby_in->{n(x)}'};" for x in plain]
    start = f"baby_in->baby_first + baby_from * {step}"
    if gets:
        t, k, value = gets
        out += [f"    const {w.type(t)} baby_stop_at = ({w.type(t)})({start} + baby_count);", f"    for ({w.type(t)} {k} = ({w.type(t)})({start}); {k} < baby_stop_at; {k}++) {{", f"        {n(counter)} = {value};"]
    else:
        out += [f"    {n(counter)} = ({ctype(counter)})({start});", "    for (int64_t baby_left = baby_count; baby_left > 0; baby_left--) {"]
    out += [*inner, "    }", f"    struct baby_mine_{tag} baby_got = {{0}};"]
    out += [f"    baby_got.{n(x)} = {n(x)};" for x in sorted({*p.sums, *p.kept})]
    out += ["    baby_got.baby_end = baby_from + baby_count == baby_in->baby_total;", f"    baby_join_{tag}(q, &baby_got);", "}"]
    f.splits += out
    ends = lambda x: (f"(uintptr_t){n(x)}", f"(uintptr_t)({n(x)} + {n(x)}n)")
    alike = " || ".join(f"({ends(x)[0]} < {ends(y)[1]} && {ends(y)[0]} < {ends(x)[1]})" for k, x in enumerate(p.lists) for y in lists if y not in p.lists[:k + 1]) or "false"      # the same memory twice
    code = [f"{pad}{{", f"{pad}    struct baby_all_{tag} baby_all = {{{', '.join([y for x in lists for y in (n(x), f'{n(x)}n')] + [n(x) for x in plain] + [first, '0'])}}};"]
    code += [f"{pad}    const int64_t baby_last = {last};", f"{pad}    if (baby_all.baby_first <= baby_last) {{", f"{pad}        baby_all.baby_total = (baby_last - baby_all.baby_first) / {step} + 1;",
             f"{pad}        struct baby_mine_{tag} baby_got = {{0}};", f"{pad}        baby_split(baby_turns_{tag}, &baby_all, baby_all.baby_total, &baby_got, sizeof baby_got, baby_join_{tag}, {alike});"]
    for x, m in sorted(p.sums.items()):
        code.append(f"{pad}        {n(x)} = ({ctype(x)})(({wide(x)}){n(x)} + baby_got.{n(x)}{')' if m is None else f') % INT64_C({m})'};" if m is None else f"{pad}        {n(x)} = ({ctype(x)})(((int64_t){n(x)} + baby_got.{n(x)}) % INT64_C({m}));")
    code += [f"{pad}        {n(x)} = baby_got.{n(x)};" for x in sorted(p.kept)]
    code.append(f"{pad}        {n(counter)} = ({ctype(counter)})(baby_all.baby_first + {'(baby_all.baby_total - 1)' if gets else f'baby_all.baby_total * {step}'});")
    return [*code, f"{pad}    }}", f"{pad}}}"]
