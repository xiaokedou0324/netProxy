import io
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
import os
import subprocess
import psutil
import toml  # 需要安装toml库解析配置文件
import threading  # 新增：用于多线程处理
import datetime  # 新增：用于日志日期戳
import sys  # 新增：用于获取可执行文件路径
from typing import Optional, Dict, Any
# 需要添加的导入
import pystray
from PIL import Image, ImageDraw
import tempfile
import base64



"""
frpc服务控制器 - 一个基于Tkinter的GUI应用程序，用于管理frpc (Fast Reverse Proxy Client)服务
功能包括：选择frpc工程目录、编辑配置文件、启动/停止服务以及查看运行日志
"""
class FrpcController:
    """
       frpc控制器主类，负责GUI界面创建和frpc服务管理

       Attributes:
           root (tk.Tk): 主窗口对象
           frpc_dir (str): frpc工程目录路径
           frpc_path (str): frpc可执行文件路径
           config_path (str): 配置文件路径
           config_data (Dict[str, Any]): 解析后的配置数据
           process (Optional[subprocess.Popen]): frpc进程对象
       """
    def __init__(self, root: tk.Tk) -> None:
        """
                初始化FrpcController实例

                Args:
                    root (tk.Tk): 主窗口对象
                """
        self.root = root
        self.root.title("frpc服务控制器")
        self.root.geometry("800x600")
        self.root.resizable(True, True)

        # 新增：系统托盘相关属性
        self.tray_icon = None
        self.is_minimized_to_tray = False

        # 状态变量初始化
        self.frpc_dir: str = ""  # frpc工程目录
        self.frpc_path: str = ""  # frpc.exe路径
        self.config_path: str = ""  # frpc.toml路径
        self.config_data: Dict[str, Any] = {}  # 配置文件数据
        self.process: Optional[subprocess.Popen] = None  # 启动的frpc进程

        # 创建界面
        self.create_widgets()

        # 新增：自动加载默认frpc目录
        self._auto_load_default_dir()

        # 修改窗口关闭行为
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)


        # 新增：自动加载默认目录的方法
    def _auto_load_default_dir(self) -> None:
        """自动加载默认的frpc工程目录（当前exe所在目录下的frcFiles）"""
        try:
            # 获取当前可执行文件所在目录
            exe_dir = os.path.dirname(sys.executable)
            # 构建frcFiles目录路径
            default_dir = os.path.join(exe_dir, "frcFiles")
            # 标准化路径（处理Windows路径格式）
            default_dir = os.path.normpath(default_dir)

            # 检查目录是否存在
            if os.path.isdir(default_dir):
                self.log(f"发现默认frpc目录：{default_dir}，尝试自动加载...")
                self.select_frpc_dir(default_dir)  # 使用修改后的select_frpc_dir加载目录
            else:
                self.log(f"未找到默认frpc目录：{default_dir}（如需自动加载，请在exe目录下创建frcFiles文件夹）")
        except Exception as e:
            self.log(f"自动加载目录失败：{str(e)}")
    def create_widgets(self) -> None:
        """创建并布局所有GUI组件"""
        # 1. 目录选择区域
        dir_frame = tk.Frame(self.root)
        dir_frame.pack(fill=tk.X, padx=10, pady=5)

        tk.Label(dir_frame, text="frpc工程目录:").pack(side=tk.LEFT, padx=5)
        self.dir_entry = tk.Entry(dir_frame, width=60)
        self.dir_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        tk.Button(dir_frame, text="浏览", command=self.select_frpc_dir).pack(side=tk.LEFT, padx=5)

        # 2. 配置编辑区域
        config_frame = tk.Frame(self.root)
        config_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        config_frame.pack_propagate(False)  # 禁用内容自适应大小
        config_frame.config(height=200)  # 设置适中高度（200像素）

        # 新增：配置修改控制区域
        config_control_frame = tk.Frame(config_frame)
        config_control_frame.pack(fill=tk.X, padx=5, pady=2)

        tk.Label(config_control_frame, text="frpc.toml配置:").pack(side=tk.LEFT, padx=5)
        self.allow_edit_var = tk.BooleanVar(value=False)  # 默认不允许修改
        self.edit_checkbox = tk.Checkbutton(
            config_control_frame,
            text="允许修改配置文件",
            variable=self.allow_edit_var,
            command=self.toggle_config_edit  # 勾选状态变化时触发
        )
        self.edit_checkbox.pack(side=tk.LEFT, padx=10)

        # 新增：后台运行选项
        self.background_run_var = tk.BooleanVar(value=False)
        self.background_checkbox = tk.Checkbutton(
            config_control_frame,
            text="后台运行模式",
            variable=self.background_run_var
        )
        self.background_checkbox.pack(side=tk.LEFT, padx=10)

        # 配置文本框（初始禁用编辑）
        self.config_text = scrolledtext.ScrolledText(config_frame, wrap=tk.WORD, font=("Consolas", 10), state=tk.DISABLED)
        self.config_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 3. 按钮控制区域
        btn_frame = tk.Frame(self.root)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)

        self.start_btn = tk.Button(btn_frame, text="启动frpc", command=self.start_frpc, width=15, bg="#4CAF50", fg="white")
        self.start_btn.pack(side=tk.LEFT, padx=10)

        self.stop_btn = tk.Button(btn_frame, text="停止frpc", command=self.stop_frpc, width=15, bg="#f44336", fg="white", state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=10)

        # 新增：强制停止按钮
        self.force_stop_btn = tk.Button(btn_frame, text="强制停止", command=self.force_stop_frpc, width=15, bg="#ff9800", fg="white")
        self.force_stop_btn.pack(side=tk.LEFT, padx=10)

        # 新增：重启按钮
        self.restart_btn = tk.Button(btn_frame, text="重启frpc", command=self.restart_frpc, width=15, bg="#ffc107", fg="black", state=tk.DISABLED)
        self.restart_btn.pack(side=tk.LEFT, padx=10)

        self.save_btn = tk.Button(btn_frame, text="保存配置", command=self.save_config, width=15, bg="#2196F3", fg="white", state=tk.DISABLED)
        self.save_btn.pack(side=tk.LEFT, padx=10)

        # 新增：最小化到托盘按钮
        self.minimize_btn = tk.Button(btn_frame, text="最小化到托盘", command=self.minimize_to_tray, width=15,
                                      bg="#9C27B0", fg="white")
        self.minimize_btn.pack(side=tk.LEFT, padx=10)


        # 4. 日志显示区域
        log_frame = tk.Frame(self.root)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        log_frame.pack_propagate(False)  # 禁用内容自适应大小
        log_frame.config(height=250)  # 设置适中高度（250像素）

        tk.Label(log_frame, text="运行日志:").pack(anchor=tk.W, padx=5)
        self.log_text = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, font=("Consolas", 9), state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def log(self, message: str) -> None:
        """
         添加日志到日志显示区域并保存到文件

         Args:
             message (str): 要记录的日志消息
         """
        # 添加到界面
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)  # 滚动到最新日志
        self.log_text.config(state=tk.DISABLED)

        # 保存到文件（使用frpc目录或当前工作目录作为基础）
        base_dir = self.frpc_dir if self.frpc_dir else os.getcwd()
        try:
            # 创建log文件夹（如果不存在）
            log_dir = os.path.join(base_dir, "log")
            os.makedirs(log_dir, exist_ok=True)

            # 按日期生成日志文件名
            current_date = datetime.datetime.now().strftime("%Y-%m-%d")
            log_file_path = os.path.join(log_dir, f"{current_date}.log")

            # 添加时间戳并写入日志
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(log_file_path, "a", encoding="utf-8") as f:
                f.write(f"[{timestamp}] {message}\n")
        except Exception as e:
            # 日志写入失败时仅在界面显示错误，不中断主程序
            self.log_text.config(state=tk.NORMAL)
            self.log_text.insert(tk.END, f"[日志保存失败] {str(e)}\n")
            self.log_text.see(tk.END)
            self.log_text.config(state=tk.DISABLED)

    def select_frpc_dir(self, dir_path: Optional[str] = None) -> None:  # 修改：添加可选参数
        """选择frpc工程目录并加载配置"""
        if dir_path is None:  # 修改：如果未提供路径则显示对话框
            dir_path = filedialog.askdirectory(title="选择frpc工程目录")
        if not dir_path:
            return
        # 标准化路径（将/转换为\，适应Windows系统）
        dir_path = os.path.normpath(dir_path)  # 新增：标准化路径

        # 校验目录是否包含必要文件
        frpc_exe = os.path.join(dir_path, "frpc.exe")
        frpc_toml = os.path.join(dir_path, "frpc.toml")

        if not os.path.exists(frpc_exe):
            messagebox.showerror("错误", f"目录中未找到frpc.exe：\n{dir_path}")
            return
        if not os.path.exists(frpc_toml):
            messagebox.showerror("错误", f"目录中未找到frpc.toml：\n{dir_path}")
            return

        # 加载配置文件
        try:
            with open(frpc_toml, "r", encoding="utf-8") as f:
                self.config_data = toml.load(f)
                config_str = toml.dumps(self.config_data)

                # 关键修改：无论是否允许修改，始终加载配置到文本框
                self.config_text.config(state=tk.NORMAL)  # 临时启用编辑状态以插入内容
                self.config_text.delete(1.0, tk.END)
                self.config_text.insert(1.0, config_str)

                # 根据勾选框状态决定是否禁用编辑
                if not self.allow_edit_var.get():
                    self.config_text.config(state=tk.DISABLED)

                # 根据勾选框状态更新保存按钮
                self.save_btn.config(state=tk.NORMAL if self.allow_edit_var.get() else tk.DISABLED)
        except Exception as e:
            messagebox.showerror("配置加载失败", f"解析frpc.toml出错：\n{str(e)}")
            return

        # 更新状态变量
        self.frpc_dir = dir_path
        self.frpc_path = frpc_exe
        self.config_path = frpc_toml
        self.dir_entry.delete(0, tk.END)
        self.dir_entry.insert(0, dir_path)

        # 启用按钮
        self.save_btn.config(state=tk.NORMAL)
        self.log(f"成功加载frpc工程目录：{dir_path}")

    def save_config(self) -> None:
        """保存编辑后的配置到frpc.toml"""
        if not self.config_path:
            return

        try:
            # 从文本框解析配置
            config_str = self.config_text.get(1.0, tk.END).strip()
            new_config = toml.loads(config_str)  # 先解析验证格式

            # 保存到文件
            with open(self.config_path, "w", encoding="utf-8") as f:
                toml.dump(new_config, f)

            self.config_data = new_config
            self.log("配置文件已保存")
            messagebox.showinfo("成功", "frpc.toml配置保存成功")
        except Exception as e:
            messagebox.showerror("保存失败", f"配置格式错误：\n{str(e)}")

    def minimize_to_tray(self):
        """最小化窗口到系统托盘"""
        if not self.tray_icon:
            self.create_tray_icon()

        # 隐藏主窗口
        self.root.withdraw()
        self.is_minimized_to_tray = True

        # 显示托盘图标
        self.tray_icon.run_detached()
        self.log("程序已最小化到系统托盘")

    def restore_from_tray(self, icon, item):
        """从系统托盘恢复窗口"""
        # 隐藏托盘图标
        icon.stop()
        self.tray_icon = None

        # 显示主窗口
        self.root.deiconify()
        self.is_minimized_to_tray = False
        self.log("程序从系统托盘恢复")

    def exit_from_tray(self, icon, item):
        """从系统托盘退出程序"""
        icon.stop()
        self.root.quit()

    def create_tray_icon(self):
        image = None
        """创建系统托盘图标"""
        # 尝试加载自定义图标文件
        icon_path = None
        if self.frpc_dir:
            # 检查frpc目录下是否有图标文件
            possible_icon_names = ["icon.png", "frpc.ico", "app_icon.png", "icon.ico"]
            for icon_name in possible_icon_names:
                possible_path = os.path.join(self.frpc_dir, icon_name)
                if os.path.exists(possible_path):
                    icon_path = possible_path
                    break

        # 如果找到了图标文件，加载它
        if icon_path and os.path.exists(icon_path):
            try:
                image = Image.open(icon_path)
            except Exception as e:
                self.log(f"无法加载图标文件 {icon_path}: {str(e)}，尝试其他方式")
        # 如果仍未加载成功，尝试从配置文件或base64加载
        if image is None:
            image = self.load_icon_from_base64()
            # 如果仍然没有图标，使用默认图标
        if image is None:
            # 创建简单的图标
            image = Image.new('RGB', (64, 64), color=(73, 109, 137))
            d = ImageDraw.Draw(image)
            d.rectangle([10, 10, 54, 54], fill=(255, 255, 255))
            d.text((20, 20), "F", fill=(0, 0, 0))

        # 创建菜单
        menu = pystray.Menu(
            pystray.MenuItem("恢复", self.restore_from_tray),
            pystray.MenuItem("退出", self.exit_from_tray)
        )

        # 创建托盘图标
        self.tray_icon = pystray.Icon("frpc_controller", image, "frpc控制器", menu)

    def load_icon_from_base64(self):
        """从base64字符串加载图标"""
        try:
            # 检查配置文件中是否有base64图标数据
            if self.config_data and 'ui' in self.config_data:
                ui_config = self.config_data['ui']
                if 'icon_base64' in ui_config:
                    base64_string = ui_config['icon_base64']
                    # 解码base64字符串
                    image_data = base64.b64decode(base64_string)
                    # 创建图像
                    image = Image.open(io.BytesIO(image_data))
                    return image
        except Exception as e:
            self.log(f"从base64加载图标失败: {str(e)}")

        return None

    def create_default_icon(self):
        """创建默认图标"""
        image = Image.new('RGB', (64, 64), color=(73, 109, 137))
        d = ImageDraw.Draw(image)
        d.rectangle([10, 10, 54, 54], fill=(255, 255, 255))
        d.text((20, 20), "F", fill=(0, 0, 0))
        return image

    def save_icon_to_base64(self, icon_path):
        """将图标文件转换为base64并保存到配置（辅助方法）"""
        try:
            with open(icon_path, "rb") as image_file:
                # 读取图片文件
                image_data = image_file.read()
                # 转换为base64
                base64_string = base64.b64encode(image_data).decode('utf-8')

                # 保存到配置数据
                if 'ui' not in self.config_data:
                    self.config_data['ui'] = {}
                self.config_data['ui']['icon_base64'] = base64_string

                # 保存配置文件
                if self.config_path:
                    with open(self.config_path, "w", encoding="utf-8") as f:
                        toml.dump(self.config_data, f)

                return base64_string
        except Exception as e:
            self.log(f"保存图标到base64失败: {str(e)}")
            return None

    def on_closing(self):
        """处理窗口关闭事件"""
        if self.background_run_var.get():
            # 如果启用了后台运行，则最小化到托盘而不是退出
            self.minimize_to_tray()
        else:
            # 正常退出
            if self.tray_icon:
                self.tray_icon.stop()
            self.root.destroy()

    def start_frpc(self) -> None:
        """启动frpc服务
        构建启动命令并在子进程中执行，使用单独线程读取输出
        （使用绝对路径：选择目录/frpc.exe -c 选择目录/frpc.toml）
        """
        if not self.frpc_dir:
            messagebox.showerror("错误", "请先选择frpc工程目录")
            return

        # 1. 构建绝对路径（强制使用反斜杠）
        frpc_exe_abs = os.path.join(self.frpc_dir, "frpc.exe")
        frpc_toml_abs = os.path.join(self.frpc_dir, "frpc.toml")

        # 标准化路径（将/转换为\，处理特殊符号）
        frpc_exe_abs = os.path.normpath(frpc_exe_abs)
        frpc_toml_abs = os.path.normpath(frpc_toml_abs)

        # 2. 校验文件是否存在
        if not os.path.exists(frpc_exe_abs):
            messagebox.showerror("错误", f"frpc.exe不存在：\n{frpc_exe_abs}")
            return
        if not os.path.exists(frpc_toml_abs):
            messagebox.showerror("错误", f"frpc.toml不存在：\n{frpc_toml_abs}")
            return

        # 3. 检查是否已启动
        if self.process and self.process.poll() is None:
            messagebox.showwarning("提示", "frpc已在运行中")
            return

        try:
            # 4. 执行启动命令：绝对路径frpc.exe -c 绝对路径frpc.toml
            self.process = subprocess.Popen(
                [frpc_exe_abs, "-c", frpc_toml_abs],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                creationflags=subprocess.CREATE_NO_WINDOW  # 新增：隐藏命令行窗口
            )

            self.log(f"启动命令：{frpc_exe_abs} -c {frpc_toml_abs}")
            self.log("frpc服务已启动...")
            self.start_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
            self.restart_btn.config(state=tk.NORMAL)  # 新增：启用重启按钮
            self.save_btn.config(state=tk.DISABLED)

            # 关键修改：用子线程读取日志，避免阻塞GUI
            self.log_thread = threading.Thread(target=self.read_frpc_output, daemon=True)
            self.log_thread.start()  # 启动线程
            # 实时读取输出日志
            # self.root.after(100, self.read_frpc_output)

            # 如果启用了后台运行且当前已最小化到托盘，则保持最小化状态
            if self.background_run_var.get() and self.is_minimized_to_tray:
                self.log("frpc在后台运行中...")

        except Exception as e:
            self.log(f"启动失败：{str(e)}")
            messagebox.showerror("启动失败", str(e))

    def read_frpc_output(self) -> None:
        """
        在子线程中循环读取frpc输出日志
        使用主线程更新UI显示日志内容
        """
        if not self.process:
            return

        # 循环读取直到进程结束
        while self.process.poll() is None:
            try:
                # 读取一行输出（设置超时，避免阻塞线程）
                line = self.process.stdout.readline()
                if line:
                    # 用主线程更新日志（tkinter要求GUI操作在主线程）
                    self.root.after(0, self.log, line.strip())
                else:
                    # 无输出时短暂休眠，减少CPU占用
                    import time
                    time.sleep(0.1)
            except Exception as e:
                self.root.after(0, self.log, f"日志读取错误：{str(e)}")
                break

        # 进程结束后更新状态
        self.root.after(0, self._on_process_exit)

    def _on_process_exit(self) -> None:
        """进程退出后在主线程更新界面状态"""
        self.log("frpc服务已停止（可能异常退出）")
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.save_btn.config(state=tk.NORMAL)
        self.process = None
    def stop_frpc(self) -> None:
        """
        停止frpc服务
        优先终止当前程序启动的进程，其次查找并终止系统中同名进程
        """
        # 方法1：如果是当前程序启动的进程，直接终止
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait()
            self.log("已终止frpc服务")
            self.process = None
        else:
            # 方法2：查找系统中所有frpc.exe进程并杀死
            killed = False
            for proc in psutil.process_iter(["name", "exe"]):
                try:
                    if proc.info["name"] == "frpc.exe" and os.path.dirname(proc.info["exe"]) == self.frpc_dir:
                        proc.kill()
                        killed = True
                        self.log(f"已杀死frpc进程（PID: {proc.pid}）")
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            if not killed:
                self.log("未找到运行中的frpc进程")

        # 更新按钮状态
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.restart_btn.config(state=tk.DISABLED)  # 新增：禁用重启按钮
        self.save_btn.config(state=tk.NORMAL if self.config_lock_var.get() and self.frpc_dir else tk.DISABLED)

    def toggle_config_edit(self) -> None:
        """根据勾选框状态切换配置文件编辑权限"""
        if self.allow_edit_var.get():
            # 允许修改：启用文本框和保存按钮
            self.config_text.config(state=tk.NORMAL)
            if self.frpc_dir:  # 仅在已选择目录时启用保存按钮
                self.save_btn.config(state=tk.NORMAL)
        else:
            # 禁止修改：禁用文本框和保存按钮
            self.config_text.config(state=tk.DISABLED)
            self.save_btn.config(state=tk.DISABLED)

    def force_stop_frpc(self) -> None:
        """强制停止所有frpc进程"""
        killed = False
        for proc in psutil.process_iter(["name", "exe"]):
            try:
                if proc.info["name"] == "frpc.exe":
                    # 如果指定了目录，只杀该目录下的进程，否则杀所有
                    #if not self.frpc_dir or os.path.dirname(proc.info["exe"]) == self.frpc_dir:
                    proc.kill()
                    killed = True
                    self.log(f"已强制杀死frpc进程（PID: {proc.pid}）")
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        if killed:
            self.log("所有frpc进程已强制停止")
            # 更新按钮状态
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
            self.restart_btn.config(state=tk.DISABLED)
            self.process = None
        else:
            self.log("未找到运行中的frpc进程")

    def is_frpc_running(self) -> bool:
        """检查frpc进程是否仍在运行（新增辅助方法）"""
        # 检查当前记录的进程
        if self.process and self.process.poll() is None:
            return True

        # 检查系统中可能残留的frpc进程
        for proc in psutil.process_iter(["name", "exe"]):
            try:
                if (proc.info["name"] == "frpc.exe" and
                    os.path.dirname(proc.info["exe"]) == self.frpc_dir):
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied, KeyError):
                continue
        return False
        self.stop_frpc()  # 先执行停止操作

        # 动态检查进程是否已完全终止
        def check_and_start():
            if self.is_frpc_running():
                # 进程仍在运行，1秒后再次检查
                self.root.after(1000, check_and_start)
            else:
                # 进程已完全终止，安全启动新进程
                self.start_frpc()

        # 初始延迟500ms开始检查（给stop_frpc足够时间执行）
        self.root.after(500, check_and_start)
        """修复版重启逻辑：动态检查进程状态后启动"""

    def restart_frpc(self) -> None:
        """修复版重启逻辑：动态检查进程状态后启动"""
        self.log("正在重启frpc服务...")
        try:
            self.stop_frpc()  # 先执行停止操作
        except :
            # 动态检查进程是否已完全终止
            def check_and_start():
                if self.is_frpc_running():
                    # 进程仍在运行，1秒后再次检查
                    self.root.after(1000, check_and_start)
                else:
                    # 进程已完全终止，安全启动新进程
                    self.start_frpc()

            # 初始延迟500ms开始检查（给stop_frpc足够时间执行）
            self.root.after(500, check_and_start)

if __name__ == "__main__":
    # 确保中文显示正常
    root = tk.Tk()
    app = FrpcController(root)
    root.mainloop()