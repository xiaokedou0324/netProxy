@echo off
chcp 65001 > nul
title frpc控制器一键打包工具

:: ==============================================
:: 配置区（可根据你的实际情况修改）
:: ==============================================
set "PROJECT_DIR=E:\py_workspace\netProxy\netProxy"  :: 你的项目根目录（含bat_config_gui.py）
set "MAIN_SCRIPT=bat_config_gui.py"                  :: 主程序文件名
set "ICON_FILE=frpc_icon.ico"                        :: 图标文件（放在项目根目录，无则留空）
set "EXE_NAME=frpc控制器"                            :: 最终生成的exe文件名
::set "VENV_DIR=%PROJECT_DIR%\.venv"                   :: 虚拟环境目录


:: ==============================================
:: 新增：检查并创建项目目录
:: ==============================================
echo 【预处理】检查项目目录...
if not exist "%PROJECT_DIR%" (
    echo 项目目录不存在，正在创建：%PROJECT_DIR%
    mkdir "%PROJECT_DIR%"
    if %errorlevel% neq 0 (
        echo 错误：创建项目目录失败！请手动创建或检查权限。
        pause
        exit /b 1
    )
)


:: ==============================================
:: 第一步：检查Python环境au
:: ==============================================
echo 【1/5】检查Python环境...
where python > nul 2>nul
if %errorlevel% neq 0 (
    echo 错误：未找到Python环境，请先安装Python 3.10+并添加到系统PATH！
    pause
    exit /b 1
)
python --version | findstr "3.10" > nul 2>nul
if %errorlevel% neq 0 (
    echo 警告：推荐使用Python 3.10版本，当前版本可能存在兼容性问题！
    pause
)

:: ==============================================
:: 第二步：创建并激活虚拟环境
:: ==============================================
echo.
echo 【2.1/5】删除虚拟环境...
rmdir /s /q .venv
if %errorlevel% neq 0 (
    echo 错误：虚拟环境删除失败！
    pause
    exit /b 1
)


:: ==============================================
:: 第二步：创建虚拟环境（使用绝对路径，避免变量嵌套）
:: ==============================================
echo.
echo 【2/5】创建虚拟环境...
set "VENV_DIR=%PROJECT_DIR%\.venv"  :: 虚拟环境目录（简化为venv，避免.venv可能的解析问题）
if not exist "%VENV_DIR%" (
    echo 正在创建虚拟环境：%VENV_DIR%
:: 直接使用绝对路径调用python，避免环境变量问题
    E:\delvop\Python310\python.exe -m venv "%VENV_DIR%"  :: 替换为你的Python安装路径！
    if %errorlevel% neq 0 (
        echo 错误：虚拟环境创建失败！请检查Python路径是否正确。
        pause
        exit /b 1
    )
)

:: 激活虚拟环境
call "%VENV_DIR%\Scripts\activate.bat"
if %errorlevel% neq 0 (
    echo 错误：虚拟环境激活失败！
    pause
    exit /b 1
)
echo 虚拟环境激活成功（当前环境：%VENV_DIR%）


:: ==============================================
:: 第三步：安装依赖库
:: ==============================================
echo.
echo 【3/5】安装依赖库...
pip install --upgrade pip > nul 2>nul
pip install toml==0.10.2 psutil==5.9.5 pyinstaller==5.13.2 pillow==10.3.0 > nul 2>nul

:: 验证依赖是否安装成功
pip list | findstr "toml psutil pyinstaller pillow" > nul 2>nul
if %errorlevel% neq 0 (
    echo 错误：依赖库安装不完整！
    pause
    exit /b 1
)
echo 依赖库安装完成


:: ==============================================
:: 第四步：执行打包命令
:: ==============================================
echo.
echo 【4/5】开始打包exe...
cd /d "%PROJECT_DIR%"

:: 构建打包参数（根据是否有图标调整）
set "PACK_CMD=pyinstaller -F -w --name="%EXE_NAME%" --hidden-import=toml --hidden-import=psutil --paths="%VENV_DIR%\Lib\site-packages" "%MAIN_SCRIPT%""
if exist "%ICON_FILE%" (
    set "PACK_CMD=%PACK_CMD% --icon="%ICON_FILE%""
)

:: 执行打包
%PACK_CMD%
if %errorlevel% neq 0 (
    echo 错误：打包失败！
    deactivate
    pause
    exit /b 1
)


:: ==============================================
:: 第五步：清理文件+提示结果
:: ==============================================
echo.
echo 【5/5】打包完成，开始清理临时文件...

:: 删除打包残留（保留dist和exe）
if exist "build" rd /s /q "build"
if exist "%EXE_NAME%.spec" del /f /q "%EXE_NAME%.spec"

:: 提示结果
echo.
echo ==============================================
echo 一键打包完成！
echo 生成路径：%PROJECT_DIR%\dist\%EXE_NAME%.exe
echo 可直接复制到桌面运行
echo ==============================================

deactivate
pause
exit /b 0

:: ==============================================
:: 清理并提示结果
:: ==============================================
echo.
echo 打包完成！
echo 生成路径：%PROJECT_DIR%\dist\%EXE_NAME%.exe
pause