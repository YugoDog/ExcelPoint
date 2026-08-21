# Win7 兼容版部署说明

本说明适用于在 **Windows 7 SP1 (64 位)** 上运行本项目打包出的 exe。

## 一、产物位置

| 文件 | 说明 |
|------|------|
| `dist-win7\ExcelPointV1-win7.exe` | Win7 兼容单文件版（约 58MB，Python 3.9.13 构建，**已内嵌缺失的系统 API Set DLL**） |
| `scanner_config_cache.json` | 运行配置缓存（请与 exe 放在**同一目录**） |
| `vendor\api-ms-win-core-path-l1-1-0.dll` | 已内嵌进 exe，仅供日后重新打包使用，**无需向用户分发** |

> 注意：
> - `dist-win7\ExcelPointV1-win7-3.9.13-broken.exe` 是修复前的旧产物（缺 API Set DLL，在 Win7 上报错），**请勿使用**，仅作备份。
> - `dist\ExcelPointV1.exe` 是旧版（Python 3.11 构建），**无法**在 Win7 上运行，请勿使用。

## 二、部署步骤

1. **拷贝文件**：将 `ExcelPointV1-win7.exe` 和 `scanner_config_cache.json` 复制到 Win7 机器的同一个文件夹（如 `D:\ExcelPoint`）。
2. **安装 VC++ 运行库**（缺一不可）：
   - Python 3.9 程序依赖 Visual C++ 2015-2019 Redistributable (x64)。
   - 如果 Win7 上未安装，运行 exe 会提示缺失 `VCRUNTIME140.dll`。
   - 下载官方运行库 `vc_redist.x64.exe` 并在 Win7 上安装：
     `https://aka.ms/vs/16/release/vc_redist.x64.exe`
3. **安装系统补丁 KB2533623**（缺一不可，解决 "DLL load failed ... 参数错误"）：
   - Python 3.8+ 加载扩展模块依赖该补丁提供的 `SetDefaultDllDirectories` 等 API。
   - 64 位 Win7 下载并安装 `Windows6.1-KB2533623-x64.msu`：
     `https://www.microsoft.com/download/details.aspx?familyid=146ed6f7-b605-4270-8ec4-b9f0f284bb9e`
   - 安装后需重启。
4. **运行**：双击 `ExcelPointV1-win7.exe` 即可。

> **如果仍报 `api-ms-win-core-path-l1-1-0.dll` 缺失**：这是 Python 3.9 官方二进制的已知问题——`python39.dll` 依赖 Windows 8 及以后才有的系统 API Set，而它**不属于 VC++ 运行库**（运行库只带 `api-ms-win-crt-*` 那套 UCRT），所以装多少次运行库都补不上。**本次已将该 API Set 的独立实现直接内嵌进 exe**，新产物不会再报此错。请确认部署的是最新打包的 `ExcelPointV1-win7.exe`（而不是 `-broken` 备份）。

## 三、Win7 系统前置要求

- 必须为 **Windows 7 Service Pack 1 (SP1) 64 位**。
- 建议安装系统更新，特别是 **KB4474419**（SHA-2 代码签名支持），部分机器缺少该补丁时可能无法启动新版 exe。
- 已安装 VC++ 运行库时，首次启动无需联网。

## 四、构建环境（用于日后重新打包）

本兼容版使用以下构建环境，请勿改动版本：

- Python **3.9.13**（官方最后一个支持 Win7 的版本）
  - 安装路径：`%LOCALAPPDATA%\Programs\Python\Python39\python.exe`
- 虚拟环境：`.venv-win7\`（已创建）
- 依赖清单：`requirements-win7.txt`

### 重新打包命令

```powershell
# 激活 Win7 兼容环境
& "$env:LOCALAPPDATA\Programs\Python\Python39\python.exe" -m venv .venv-win7
.\.venv-win7\Scripts\python.exe -m pip install -r requirements-win7.txt

# 打包（单文件、无控制台窗口）
# 注意：必须带 --add-binary 把 API Set DLL 一起打进 exe，否则在 Win7 上会报缺失
.\.venv-win7\Scripts\pyinstaller.exe --clean --noconfirm --onefile --windowed `
    --name ExcelPointV1-win7 --distpath dist-win7 --workpath build-win7 `
    --add-binary "vendor\api-ms-win-core-path-l1-1-0.dll;." ExcelPointV1.py
```

产物输出到 `dist-win7\ExcelPointV1-win7.exe`。

## 五、版本对照表

| 组件 | Win7 兼容版 | 旧版（不兼容） |
|------|------------|---------------|
| Python | 3.9.13 | 3.11.9 |
| PyInstaller | 5.13.2 | 6.20.0 |
| numpy | 1.26.4 | 2.4.4 |
| pandas | 2.2.3 | 3.0.3 |
| PyQt5 / Qt | 5.15.11 / 5.15.2 | 5.15.11 / 5.15.2 |
| openpyxl | 3.1.5 | 3.1.5 |

## 六、已知问题：`api-ms-win-core-path-l1-1-0.dll` 缺失

### 现象

在 Win7 上运行 `ExcelPointV1-win7.exe` 弹出：
`无法启动此程序，因为计算机中丢失 api-ms-win-core-path-l1-1-0.dll`。
安装 VC++ 运行库后依然如此。

### 原因

- Python 3.9 官方发布的 `python39.dll` **静态依赖** `api-ms-win-core-path-l1-1-0.dll`（一个 PathCch 路径 API 的集合）。
- 该 API Set 属于 **Windows 8 及以后**的系统组件，**Windows 7 系统本身没有**。
- 它**不属于 VC++ 运行库**：redist 只安装 UCRT（`api-ms-win-crt-*` 系列）和 `VCRUNTIME140.dll`，不含 `api-ms-win-core-*` 系列。因此装运行库无法解决。
- 这不是 3.9.13 的"版本回归"——3.9.12 等同样如此，换更早小版本无效。

### 解决方案（已实施）

- 从开源项目 `nalexandru/api-ms-win-core-path-HACK`（基于 Wine 代码实现的独立 DLL，专门解决"Python 3.9 + Win7"）获取 x64 预编译版，存放于 `vendor\api-ms-win-core-path-l1-1-0.dll`。
- 打包时用 `--add-binary "vendor\api-ms-win-core-path-l1-1-0.dll;."` 将其内嵌进单文件 exe。运行时它与 `python39.dll` 解压到同一目录，Win7 的加载器即可找到，实现完全自包含。
- 已验证：该 DLL 为 x64 架构，导出的 22 个 `PathCch*`/`PathAlloc*` 函数完全覆盖 `python39.dll` 所需的 3 个导入函数。
- **分发时无需额外安装任何东西**（除 VC++ 运行库外，见部署步骤）。

### 开源许可提示

该 DLL 基于 Wine 代码，遵循 **LGPL 2.1** 许可（来源项目 `nalexandru/api-ms-win-core-path-HACK`）。若对外分发，请留意 LGPL 2.1 的合规要求。

## 七、已知问题：`DLL load failed while importing _socket: 参数错误`

### 现象

安装 VC++ 运行库、换上内嵌 API Set DLL 的新 exe 后，在 Win7 上启动仍弹出：
`Failed to execute script 'pyi_rth_multiprocessing' ... DLL load failed while importing _socket: 参数错误`。

### 原因（已在开发机源码层确认）

- Python 3.8+（含 3.9）为防范 DLL 劫持，在 `Python/dynload_win.c` 的
  `_PyImport_FindSharedFuncptrWindows` 中**无条件**使用
  `LOAD_LIBRARY_SEARCH_DEFAULT_DIRS | LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR`
  flags 来 `LoadLibraryExW` 加载一切扩展模块（`.pyd`，如 `_socket`、`numpy`、`pandas`、`PyQt5`）。
- 这些 flags 由系统补丁 **KB2533623** 引入（提供 `SetDefaultDllDirectories` 等 API）。
- **Win7 缺少 KB2533623** 时，`LoadLibraryExW` 直接返回 `ERROR_INVALID_PARAMETER (87)`，
  中文系统即报 **"参数错误"**。
- 因为 `numpy`/`pandas`/`PyQt5` 全是扩展模块，走同一段代码，**此问题无法通过改软件或打包规避，必须安装该补丁**。
- 这是 CPython 3.8+ 在 Win7 上运行的官方系统要求，与 VC++ 运行库无关。

### 解决方案

在 Win7 上安装 **KB2533623**（x64）：
`Windows6.1-KB2533623-x64.msu`
下载：`https://www.microsoft.com/download/details.aspx?familyid=146ed6f7-b605-4270-8ec4-b9f0f284bb9e`

安装后**重启** Win7，再运行 `ExcelPointV1-win7.exe`。

> 提示：若 Win7 长期未更新，也可直接用第三方整合包（如 UpdatePack7R2）一次性补齐所有系统补丁，其中已包含 KB2533623。
