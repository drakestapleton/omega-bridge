# Omega Bridge

<!-- languages -->
[English](README.md) · **简体中文**
<!-- /languages -->

Omega 的兼容性网关。`src/toc.om` 是一个 Omega 程序，它把经过检查、有界的 Omega 子集转换为可执行的 C 和 Python；`src/native.om` 生成绑定，让现有的 C、C++、Python、Rust、Zig 和 Go 代码能够调用编译后的 Omega；`src/gpu_adapter.om` 协商并准入 GPU 产物，不运行任何核函数。采用 Apache-2.0 WITH LLVM-exception 许可。

所有权规则（[ARCH-0042](https://github.com/aien-dev/aien-architecture-mv/pull/342)，已接受（Drake，2026-10-30））：Omega 负责计算，CUDA++ 负责 GPU 执行，Omega Bridge 负责兼容性。

- **Omega Bridge（本仓库）** 负责兼容性：转换为 C 和 Python、原生调用绑定、框架接入（MAX 一致性；PyTorch 和 GGML 待完成（#23/#30，ggml-omega#1/#2））以及 GPU 产物协商。它的存在是为了让现有生态无需重写就能采用 Omega；它让这些生态成为可选项，而不会把 Omega 限定在它们之上。
- **[Omega](https://github.com/aien-dev/omega-mv)** 负责计算：语言及其语义、种子自举编译器及其锁定版本。本仓库使用该编译器构建；它不是第二个 Omega 编译器。目前 `tools/bootstrap.sh` 自行重放种子，`src/toc.om` 保留自己的前端；两者都维持现状，新的编译器工作归入 Omega（[omega-mv#870](https://github.com/aien-dev/omega-mv/issues/870)，[omega-mv#871](https://github.com/aien-dev/omega-mv/issues/871)）。
- **[CUDA++](https://github.com/aien-dev/CUDApp)** 负责 GPU 执行：编码器、GPU 代码生成、cubin 写入器、产物准入、驱动客户端和运行时。Omega 的设备端运行在这里经由 CUDA++ 完成（`conformance/build.sh` 将 `conformance/omega_runner.c` 与其 `libomega_gpu.a` 链接；`tools/run-device-window.sh` 调用其 `cubin_probe`）。

锁定版本的 Omega 编译器的纯源码自举目前需要 Linux AArch64。生成的 C 使用 GNU C11 和 POSIX；生成的 Python 使用 Python 3。本分支有本地差分测试和调用方演示；发布前仍需独立评审。本项目不主张任何通用的转换能力或性能提升。

## 工作原理 / 我是如何构建它的

`tools/bridge c|python file.om` 会检查两个哈希：转换器对照其源码，种子编译器对照锁定值 `191b776e…`。随后它对输入做一次快照。锁定版本的 Omega 种子编译器检查整个单元，`build/bridge`（由 `src/toc.om` 编译而来）把该快照解析为带类型的表达式节点。彼此独立的写入器根据这些节点生成 C 或 Python。生成的程序与原生 Omega 打印相同的输出、以相同的状态退出，并以相同的代码触发陷阱。子集之外的特性会被拒绝，给出其错误码，stdout 上不输出任何内容。转换从不安装任何东西，因此回滚就是不再导入该文件。

`src/toc.om` 是从基础提交 `29b12760` 上未提交的 omega 源码中恢复的。原样运行时，它的代码生成器在 20 个继承下来的用例中失败了 8 个：陷阱变成了 exit 0 或段错误（[evidence/01-recovered-red.log](evidence/01-recovered-red.log)）。它已被经过检查的类型化节点取代。限制：仅支持标量子集（不支持文本、浮点数或堆），而且自举证明的是不动点，而不是 DDC。[详细说明](docs/WALKTHROUGH.md)包含完整经过、源码映射，以及一份离线操作步骤，其中有一个正向用例、一个拒绝用例（exit 24）和一个篡改锁定值的对照（exit 65）。

从精确锁定的源码构建：

```sh
quiet-build tools/bootstrap.sh
quiet-build tools/build.sh
quiet-build tools/test.sh
```

在没有 quiet-build 的主机上，请直接运行这些脚本。自举过程会获取 docs/PROVENANCE.md 中记录的那个确切的 Omega 源码提交。需要能够访问上游仓库。已有的检出副本可以通过 OMEGA_SOURCE 提供源码；它只会被读取。本仓库不存放任何编译器二进制文件。如果你已经有经过鉴定的种子，可以用 OMEGA_SEED 指定它；其指纹会被强制校验。

`Portable bridge behavior` 工作流在一次性的 Linux AArch64 运行器上运行现有的基线测试套件、`tests/seeded.py`、`tests/seeded_float.py`、`tests/seeded_views.py` 和 `tests/freest.py`。它从源码自举基线，检查确切的种子自举编译器哈希，并运行锁定的 CUDApp 修订/纪元根。这是对可执行行为和拒绝路径的覆盖，不是 CodeQL，也不是设备鉴定。原生 x86 编译 C 的使用方覆盖单独放在 CUDApp 的 `Ampere native x86 host` 工作流中；失败的原生 Omega compiler923 不是这两条路线中任何一条的依赖。

标量配置只在移位次数是字面量，或是小于操作数宽度的已解析标量常量时，才接受无符号移位。动态、负数、布尔、有符号操作数和超出宽度的移位，在整个单元中（包括未使用的辅助函数）仍然会被拒绝。次数校验先于代码生成；生成的 C 使用无符号运算，并把左移结果掩码到源宽度。`tests/freest.py` 将被接受的移位与锁定的种子进行比较，并用一个方向错误的变异体检验结果。

转换并运行一个示例：

```sh
tools/bridge c tests/fixtures/fib.om > build/fib.c
gcc -std=gnu11 -O2 build/fib.c -o build/fib
build/fib
tools/bridge python tests/fixtures/fib.om > build/fib.py
python3 build/fib.py
```

只有整个转换成功后，输出才会写到 stdout。源码校验是强制的。转换会创建隔离的临时构建文件，从不安装或替换任何应用。在决定链接或导入之前，请先检查生成的输出。

运行真实的 C 和 Python 应用调用方：

```sh
quiet-build python3 tests/attachments.py
```

参见[支持的特性与限制](docs/CAPABILITIES.md)、[调用方 ABI 与所有权](docs/ABI.md)、[设计与研究决策](docs/DESIGN.md)以及[来源记录](docs/PROVENANCE.md)。C/Python 转换器明确不支持堆操作和其他目标语言。只读文本常量在基线 `tools/bridge c|python` 中可以精确转换（[文本转换](docs/TEXT-CONVERSION.md)，由 `tests/text.py` 检查）；内联文本字面量仍被拒绝。附加的种子 C 前端支持 f32/f64 标量、常量、算术和 fsqrt、公开的浮点标量，以及 ushort/uint/f32 视图和数组（`tools/bridge-seeded c|h`，由 `tests/seeded_float.py` 和 `tests/seeded_views.py` 检查）。原生的 `tools/native --float` 配置还在 C、Python、Rust、Zig 和 Go 中提供带类型的标量浮点数（`tests/native/float.py`）；它的编译器锁定版本独立于基线。GPU 互操作是一个独立的、需主动启用的适配器边界（它不转换任何主机程序）：参见 [GPU 适配器](docs/GPU-ADAPTER.md)和[支持矩阵](docs/GPU-SUPPORT-MATRIX.md)。Python/C 输入转换尚未实现。Python 测试框架只是基础设施；全部转换逻辑和两个运行时生成器都在 [src/toc.om](src/toc.om) 中。

C 共享库：`tools/bridge-seeded lib-c|lib-h|lib-map unit.om`（cabi-1）把一个带有 `note cabi` 声明的种子自举 Omega 单元降级为库 C 代码、一个公开头文件和一个版本脚本；导出函数带锁封装，只在边界检查通过后才发布输出，并附带一个由 `build/bridge` 重新验证的来源尾部记录。由种子门禁 `tests/cabi/gate.om` 检查；参见 [C ABI 库模式](docs/CAPABILITIES.md#c-abi-library-mode-cabi-1-omega-bridge83)。

PyTorch：`torch.compile(model, backend="omega")` 通过原生调用 ABI 调用由 Omega 生成的 AArch64 核函数，在 CPU 上运行一小组 float32 core-ATen 算子（mm、addmm、2-D 转置、add、relu、softmax），其余一律拒绝。`pytorch/omega_torch/` 下的 Python 是临时胶水代码，不计算任何张量值。仅在 CPU 上对照 PyTorch 的 eager 模式运行过；参见 [docs/OMEGA-TORCH.md](docs/OMEGA-TORCH.md)。

DeepInfer（deepseek-ai/DeepInfer）是一个拟议中的翻译与接入目标；它的清单、实测的导入覆盖率和扩展计划见 [DeepInfer 作为桥接目标](docs/DEEPINFER.md)。

从六种语言原地调用编译后的 Omega（原生调用适配器，这是与转换不同的另一项主张：它运行 Omega 自己的机器码，并不会把 Omega 变成另一种语言）：

```sh
OMEGA_NATIVE_OMC=<seeded omc> tools/native build/native tests/native/madd.om
```

这会写出 `libomega_native.so`，并根据相同的 Omega 签名写出 `omega_native.h`（C 和 C++）、`omega_native.py`、`omega_native.rs`、`omega_native.zig` 和 `omega_native.go`；程序包含或导入对应的文件并调用 `omega_madd`，无需手工声明任何内容。由同一个生成器 [src/native.om](src/native.om) 写出全部六个文件。契约、限制和鉴定运行见[原生调用 ABI](docs/NATIVE-ABI.md)。

一个完整的集成示例：[examples/deepinfer](examples/deepinfer/README.md) 用一个通过这些绑定调用的 OM-2 单元取代 DeepInfer 的 `FlopsEstimator` 成对计数辅助函数，并与锁定的上游代码做了差分测试。

`f32` 和 `ushort` 数组类型（4 字节和 2 字节元素）由 `OMEGA_NATIVE_OMC=<seeded omc> sh tests/native/kinds.sh` 完成鉴定。契约见[原生调用 ABI](docs/NATIVE-ABI.md)。

`tools/native --host` 在分阶段的上下文格式编译器下接受九个 OM-2 文件/身份字、三个时钟和十二个有界设备字。默认选择 AArch64 Linux，或用 `--target x86linux` 选择 x86-64 Linux；每个托管目标都强制使用自己的编译器指纹。不带该标志时，所有主机字都会被拒绝。映射库保留 default128-slot 导出，并新增以 capacity1..4098 选择显式上下文的 C 导出。自有的固定绑定只替换 PROT_NONE 预留区。绑定失败时，令牌会在清理成功后注销；清理失败则会隔离该自有槽位，直到 `mapdrop` 重试。这是一份**契约草案，合并前须经 Drake 批准**。编译器保管、生成所有权和销毁规则见[原生调用 ABI](docs/NATIVE-ABI.md)。`tests/native/v2/dev/run.py` 在 AArch64 上运行 libc ioctl 比对、共享 memfd 发布、固定绑定/上下文对照以及运行时/编译器变异体。`tests/native/x86/device.py` 在 QEMU10.0.14 参照基准下运行相同的测试夹具，并增加 x86 系统调用和 MFENCE 对照。模拟运行不是原生 x86 鉴定。GPU/芯片鉴定为 NOT_RUN。

分阶段的 AArch64 配置还接受五个确切的 aien-gpu ABI1 ioctl 请求，而不是整个 `'A'` 系列。仅使用 CPU 的调用方使用 fd-1，并对照 libc 检查确切长度的防护；设备、驱动和 GPU 集成仍为 NOT_RUN。这份信任面草案同样需要 Drake 在合并前批准。确切的编译器指纹和请求列表见 `docs/NATIVE-ABI.md`。

原生目标默认为 `aarch64linux`。托管的 x86-64 SysV Linux 绑定需要显式选择；不会根据构建主机推断架构：

```sh
OMEGA_NATIVE_OMC=/path/to/baseline/omc \
OMEGA_NATIVE_X86_OMC=/path/to/x86/omc \
CC=x86_64-linux-gnu-gcc \
tools/native --target x86linux build/native-x86 tests/native/madd.om
```

构建生成器仍然需要现有锁定的 `OMEGA_NATIVE_OMC`。单独锁定的 `OMEGA_NATIVE_X86_OMC` 可编译 OM-1 和 OM-2 两种输入；它的目标指令不会加入源码身份。锁定值和确切的生成器契约见[原生调用 ABI](docs/NATIVE-ABI.md#target-selection-and-compiler-custody)。`--freestanding` 也接受 `--target x86linux`（omega-mv#940）。交叉构建一个库并不会执行它的调用方。QEMU 结果是模拟器证据，不是原生 x86-64 鉴定；在 x86-64 主机上实际运行之前，原生执行一直是 NOT_RUN。历史上的 AArch64 证据不能为这次 x86 集成提供鉴定。x86 模拟器套件通过 `QEMU_X86_64` 选择其参照基准；请使用[原生调用 ABI](docs/NATIVE-ABI.md#x86-emulator-runner-and-qemu-oracle)中记录的未打补丁的 QEMU 10.0.14 参照基准和客户机 Python 设置。已观察到 QEMU 8.2.2 在这些调用方上存在信号和 `/proc/self/maps` 方面的限制。在当前的 x86 编译器锁定版本下，完整套件以及锁定值不匹配和工具链失败/缺失的对照均以 EMULATED 状态通过；参见[锁定的凭证](evidence/native-x86-be8c5130.json)。更早锁定版本的凭证仍保存在 `evidence/native-x86-62775d2a.json`、`evidence/native-x86-badedbb0/`、`evidence/native-x86-f7752bc5/` 和 `evidence/native-x86/` 中。物理 x86 执行仍为 NOT_RUN。

## 待推进的 Linux 内核叶函数封装实验

[`src/kernel_leaf.om`](src/kernel_leaf.om) 为配套的受限 `kleaf` 编译器实验生成一个固定符号的 AArch64 汇编封装。它与所检查的 Linux `7.0.0-1019-nvidia` 叶函数跟踪/PAC 元数据相匹配，而不是任意的内核 ABI。它要求可信的编译器/源码保管：成帧检查并不是通用的机器码验证器。它不实现驱动策略、Linux 副作用、模块加载器或用户空间原生跳板。

这个纯源码实验没有集成到 `tools/native` 中，不会改变任何编译器指纹或生产准入路径，也不是关于内核/GPU 鉴定的主张。编译器侧的 `seed/omc/kernel-leaf-experiment.py` 是它的主机端参照基准，并负责与 kbuild 目标文件做精确比对。GNU 汇编/目标文件工具链仍是一项已披露的构建依赖。

## 框架接入

| 框架 | 接入方式 | 范围（凭证） |
|---|---|---|
| llama.cpp / ggml | [aien-dev/ggml-omega](https://github.com/aien-dev/ggml-omega)，一个基于 `src/native.om` 构建的树外 ggml 后端 | 主机设备（草案 ggml-omega#1）：16 个算子运行在 Omega CPU 代码上；需主动启用的 `OmegaGB10` 设备（草案 ggml-omega#2）：MUL_MAT、RMS_NORM、swiglu 经由 CUDA++（CUDApp#139 `gemm_ex`）在 GB10 上运行，其余所有算子都在 ggml 的 CPU 后端上运行；在芯片上对照 CPU 后端运行 test-backend-ops，MUL_MAT 871 / RMS_NORM 7 / SWIGLU 12 个用例 OK，0 FAIL |
| PyTorch | [attach/torch](attach/torch/cudapp_torch.py)：`torch.library` 算子 `cudapp::mm`（f32、bf16、f16）和 `cudapp::swiglu`（f32），在 GB10 上调用 CUDA++（`omega_gpu_gemm_ex`、`omega_gpu_swiglu_f32`） | CPU 张量输入输出（每次调用时暂存到芯片上），不支持自动求导；对照 torch CPU 以及 `torch.library.opcheck` 和一个变异体（`attach/torch/test_cudapp_torch.py`）进行检查；凭证 `evidence/attach-gb10-20261027T0726Z/`，已在单块 GB10 上 EXERCISED |

`attach/torch` 是待迁移的主机胶水代码（在 torch ABI 层面使用 `ctypes`，开关为 `MIGRATION_PENDING`）；一旦 CUDA++ 入口可以作为 Omega 单元调用，它指定的后继者就是 `tools/native` 写出的 `omega_native.py` 绑定（即 `src/native.om` 中的 `python` 字）。两个接入都尚未在 GB10 上运行过模型：这需要一个独占的 GPU 时间窗口。

## 人类主导的智能体工程

开发遵循人类主导的智能体工程（HDAE）：由人类定义目标、架构、约束、验收标准和停止点；智能体在这些边界内实现、执行检查、诊断故障并修订。人工评审对主张、验收和发布决策负有责任。

关于该方法的文档说明和一个系统软件案例研究，参见 Gregory M. Kurtzer，[*Ginux: Building an Independent Kernel That Runs Linux Userspace through Human-Directed Agentic Engineering*（2026）](https://doi.org/10.5281/zenodo.23682548)。这一方法引用并不扩大已检查的转换子集，也不能替代独立评审。

## 许可

第一方材料依据 Apache 许可证 2.0 版并附带 LLVM 例外（`Apache-2.0 WITH LLVM-exception`）进行许可。参见 [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。LLVM 例外允许由本软件派生的已编译目标代码按接收方选择的条款再分发。第三方组件保留各自的声明。
