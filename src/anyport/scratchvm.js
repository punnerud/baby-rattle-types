// Runs an .sb3 file in Scratch's own engine and prints what its list `out` holds. For tests: node scratchvm.js FILE.sb3 (NODE_PATH: where scratch-vm is)
const log = console.log; console.log = console.warn = console.info = () => {};
const VM = require('scratch-vm');
const vm = new VM();
vm.runtime.currentStepTime = 1000 / 30;                  // as its own timer would set it; the steps are taken here
vm.runtime.turboMode = true;
vm.loadProject(require('fs').readFileSync(process.argv[2])).then(() => {
    vm.greenFlag();
    const start = Date.now();
    while (vm.runtime.threads.length && Date.now() - start < 25000) vm.runtime._step();
    const ended = vm.runtime.threads.length === 0;
    for (const v of Object.values(vm.runtime.getTargetForStage().variables)) if (v.name === 'out') for (const x of v.value) log(String(x));
    process.exit(ended ? 0 : 3);
}).catch(e => { process.stderr.write(String(e && e.stack || JSON.stringify(e)).slice(0, 1500)); process.exit(1); });
