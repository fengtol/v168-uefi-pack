# v168-uefi-pack — V168 (MT6735/MT6737T) UEFI 打包流水线（复制件）

从 [`kesry-mobile/v168-ci`](https://github.com/kesry-mobile/v168-ci) 与
[`kesry-mobile/edk2`](https://github.com/kesry-mobile/edk2) 抽出**只与 UEFI（EDK2）相关**的部分，
供研究、复现、二次开发。

- edk2 源码快照 commit：`500c60a0d216e420718e9747af1fdc478954f061`（见 `edk2/COMMIT.txt`）
- 制作日期：2026-12-26

## 目录

```
.github/workflows/edk2.yml     # UEFI 打包 Action（3 个 job：build / esp / release）
edk2/                          # V168 自己的 EDK2 代码（不含上游，构建时再取）
  overlay/Platforms/V168/v168Pkg/       平台包：v168.dsc / v168.fdf / 驱动 / 库
  overlay/Silicon/MediaTek/MT6735Pkg/   MsdcDxe（eMMC/TF）、MsdcImplLib、Mt6735I2cLib、Ncp1854Lib
  overlay/Resources/Configs/v168.toml   固件卷基址与大小
  shim/V168BootShim.S                   32 位入口 shim（原厂 LK 不切 64 位）
  tools/prepare.py                      取上游 Mu-Silicium + 叠 overlay
  tools/bootimg.py                      打包 boot-uefi-v168.img 并自检（含 LK 找设备树算法）
  tools/mkesp.sh, grub-standalone.cfg   ESP 镜像（GRUB standalone + 内核 + dtb）
assets/kernel/{Image,v168.dtb}    # 钉住的内核产物（ESP 用，来自 7.0.10 线 build run 51335429738）
tools/fetch-kernel-build.py    # 上游用它取内核；本仓库已改为 assets/kernel/，保留供参考
tools/mkrelease.py             # 组装安装包
docs/9-edk2-mt6735-community-research.md   # 选型与验收标准
docs/10-edk2-port.md                       # 启动链、内存布局、驱动清单、里程碑
docs/11-uefi-install.md                    # 安装与回退步骤
```

## 流水线（`.github/workflows/edk2.yml`）

| job | 做什么 | 产物 |
|---|---|---|
`build` | 装依赖（clang/LLVM18、nasm、aarch64-gcc）→ clone edk2 → `tools/prepare.py` 取上游 Mu-Silicium 并叠 overlay → `build_uefi.py -d v168 -r $TARGET` → `make -C edk2/shim` → 取 `v168.dtb` → `bootimg.py pack/check` | `v168-uefi`（boot-uefi-v168.img、SILICIUM_UEFI.fd、V168BootShim.bin、boot-info.json、build-info.txt、edk2-build.log、SHA256SUMS） |
`esp` | 装 grub/mtools/dosfstools + 从 Debian trixie 取 `grub-efi-arm64-bin` → 取 Image/dtb → `mkesp.sh` 生成 64 MiB FAT32 | `v168-esp`（esp-v168.img） |
`release` | 取两个 artifact → `mkrelease.py` 打包 + 文档 + 校验和 | `v168-uefi-release`（zip） |

触发：`workflow_dispatch`，输入 `edk2_branch`（默认 main）、`target`（DEBUG/RELEASE）、`use_proxy`、
`kernel_branch`（默认 `v168-7.0.10`）；另外 push 到 main 且改动本 workflow 或 `tools/fetch-kernel-build.py` 时自动跑。

## 与上游工作流的区别（本仓库已自包含，不需要改任何仓库地址）

上游 `kesry-mobile/v168-ci` 的 `edk2.yml` 会 clone `kesry-mobile/edk2`、并从 `kesry-mobile/kernel` 的
Actions artifact 取内核；本仓库把这两处都内置了：

| 上游依赖 | 本仓库做法 |
|---|---|
`kesry-mobile/edk2`（源码） | 直接使用仓库内的 `edk2/`（overlay + shim + tools），`prepare.py` 仍在构建时拉上游 Mu-Silicium |
`kesry-mobile/kernel` 的 `v168-build` artifact（`Image` + `v168.dtb`） | 钉在 `assets/kernel/`：`Image` 18,212,872 B（sha256 `1a01e590…`）、`v168.dtb` 28,803 B（sha256 `0f7090ec…`），来自 7.0.10 线 build run 51335429738 |
`docs/` 里的安装文档 | 本仓库自带 `docs/9/10/11`，`tools/mkrelease.py` 按文件名 `11-uefi-install.md`、`10-edk2-port.md` 取用 |

其余依赖走默认 `GITHUB_TOKEN`（上传/读取本仓库 artifact）即可。想换内核，直接替换 `assets/kernel/` 下两个文件后 push。

触发方式：`Actions → edk2 → Run workflow`（`target` 可选 DEBUG/RELEASE）；改动本 workflow、`edk2/**`、
`assets/kernel/**`、`tools/mkrelease.py` 或两个 doc 时，push 到 main 也会自动跑。

## 本地构建（不上 CI）

```bash
# 依赖：python3, clang/llvm, lld, nasm, aarch64-linux-gnu-gcc, uuid-dev, mtools, dosfstools, grub-common
python3 edk2/tools/prepare.py --work edk2/work            # 拉上游 + 叠 overlay
export CLANGPDB_AARCH64_PREFIX=aarch64-linux-gnu-
cd edk2/work/Mu-Silicium && python3 build_uefi.py -d v168 -r DEBUG
cd -; make -C edk2/shim
python3 edk2/tools/bootimg.py pack --shim edk2/shim/V168BootShim.bin \
    --fd edk2/work/Mu-Silicium/Build/v168Pkg/DEBUG_CLANGPDB/FV/SILICIUM_UEFI.fd \
    --dtb <内核产物>/v168.dtb --out out/boot-uefi-v168.img
python3 edk2/tools/bootimg.py check --image out/boot-uefi-v168.img --outdir out
```

## 现状（2026-12-26，真机验证记录）

- 已实机确认：32 位入口 shim → ATF → SEC 交接、借用 LK 帧缓冲显示、DXE 分发（对应里程碑 M2 的入口与显示部分）
- **卡点**：DXE dispatch 停在 `MsdcDxe` 的 eMMC 识别（`EmmcIdentification()`），屏幕末行打印
  `MsdcDxe: MSDC0 (eMMC) card reset (CMD0)` 之后无后续输出
- 已排除：分频计算。`MsdcSetMclk()` 的公式是 `Div=(SC+((Hz<<2)-1))/(Hz<<2)`、`Sclk=(SC>>2)/Div`，
  硬件先固定 /4 再除 Div；`SC≈800 MHz, Hz=400 kHz` → `Div=500`，等效总分频 2000 → **400 kHz 正确**，
  日志里 `Sclk: 399999` 是自洽的
- 待查方向：
  1. `CardReset()` → `MsdcPassThru()` → `MsdcSendCommand()` 之间的哪一步不返回（`MsdcPollInterrupts` 有超时打印
     `Interrupt poll timed out`，`MsdcSendCommand` 忙等也有 `Controller still busy before CMDn`，两者都没出现）
  2. 帧缓冲控制台是否**不滚动**导致后续行不可见 —— 用 `console-ramoops-0` 复核最可靠
  3. 访问未映射 MMIO 触发异常（无异常处理程序时表现为静默停住）：核对 `MemoryMapLib.c` 是否覆盖
     MSDC0/1、topckgen、pwrap 的全部地址
- 参考：`docs/10-edk2-port.md` §5 有入口链的离线核对记录，§8 有驱动清单

## 许可

`edk2/LICENSE`（BSD-2-Clause-Patent，来自上游），文档与工作流版权归原作者。

## 本地静态检查（避免 18 秒一轮的编译返工）

`tools/check-locals.py`：检查 C 函数体里 `for (X = ...)` 的循环变量是否已声明。
`edk2.yml` 的 build job 第一步会跑它；`.githooks/pre-commit` 在有 `edk2/**/*.c` 改动时也会跑。

```bash
python3 tools/check-locals.py $(git ls-files 'edk2/**/*.c')
```