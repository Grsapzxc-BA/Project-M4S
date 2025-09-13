import os
import json
import re
import shutil
import subprocess
import threading
import tkinter as tk
import ctypes # DPI
from tkinter import ttk, filedialog, messagebox, scrolledtext
from collections import defaultdict

ctypes.windll.shcore.SetProcessDpiAwareness(1)  # 启用DPI感知

class BiliVideoProcessor:
    def __init__(self, root):
        self.root = root
        self.root.title("B站视频处理工具")
        self.root.geometry("800x600")
        self.root.resizable(True, True)
        
        # 创建主框架
        self.main_frame = ttk.Frame(root, padding="10")
        self.main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 输入目录选择
        ttk.Label(self.main_frame, text="输入目录:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.input_path = tk.StringVar()
        ttk.Entry(self.main_frame, textvariable=self.input_path, width=50).grid(row=0, column=1, sticky=tk.W)
        ttk.Button(self.main_frame, text="浏览...", command=self.browse_input).grid(row=0, column=2, padx=5)
        
        # 输出目录选择
        ttk.Label(self.main_frame, text="输出目录:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.output_path = tk.StringVar()
        ttk.Entry(self.main_frame, textvariable=self.output_path, width=50).grid(row=1, column=1, sticky=tk.W)
        ttk.Button(self.main_frame, text="浏览...", command=self.browse_output).grid(row=1, column=2, padx=5)
        
        # 处理模式选择
        ttk.Label(self.main_frame, text="处理模式:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.mode_var = tk.StringVar(value="collection")
        ttk.Radiobutton(self.main_frame, text="合集模式", variable=self.mode_var, value="collection").grid(row=2, column=1, sticky=tk.W)
        ttk.Radiobutton(self.main_frame, text="通用模式", variable=self.mode_var, value="general").grid(row=2, column=1, sticky=tk.E)
        
        # 搜索子目录
        self.recursive_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.main_frame, text="搜索子目录", variable=self.recursive_var).grid(row=3, column=1, sticky=tk.W, pady=5)
        
        # 文件名格式配置
        ttk.Label(self.main_frame, text="文件名格式:").grid(row=4, column=0, sticky=tk.W, pady=5)
        self.filename_format = ttk.Combobox(self.main_frame, width=20)
        self.filename_format['values'] = ('tabName', 'title', 'groupTitle', 'p-tabName', 'p-title')
        self.filename_format.set('tabName')
        self.filename_format.grid(row=4, column=1, sticky=tk.W)
        
        # 进度条
        self.progress = ttk.Progressbar(self.main_frame, orient=tk.HORIZONTAL, length=300, mode='determinate')
        self.progress.grid(row=5, column=0, columnspan=3, pady=10, sticky=tk.W+tk.E)
        
        # 日志区域
        ttk.Label(self.main_frame, text="处理日志:").grid(row=6, column=0, sticky=tk.W, pady=5)
        self.log_area = scrolledtext.ScrolledText(self.main_frame, width=90, height=15)
        self.log_area.grid(row=7, column=0, columnspan=3, sticky=tk.W+tk.E)
        self.log_area.configure(state='disabled')
        
        # 按钮区域
        self.btn_frame = ttk.Frame(self.main_frame)
        self.btn_frame.grid(row=8, column=0, columnspan=3, pady=10)
        ttk.Button(self.btn_frame, text="开始处理", command=self.start_processing).pack(side=tk.LEFT, padx=5)
        ttk.Button(self.btn_frame, text="停止", command=self.stop_processing).pack(side=tk.LEFT, padx=5)
        ttk.Button(self.btn_frame, text="退出", command=root.quit).pack(side=tk.LEFT, padx=5)
        
        # 状态变量
        self.processing = False
        self.stop_requested = False
        
        # 确保ffmpeg可用
        self.ffmpeg_path = self.find_ffmpeg()
        if not self.ffmpeg_path:
            self.log_message("错误: 未找到FFmpeg! 请将ffmpeg.exe放在程序目录下的ffmpeg文件夹中")
        
        # 配置列权重
        self.main_frame.columnconfigure(1, weight=1)
        
    def browse_input(self):
        path = filedialog.askdirectory(title="选择输入目录")
        if path:
            self.input_path.set(path)
    
    def browse_output(self):
        path = filedialog.askdirectory(title="选择输出目录")
        if path:
            self.output_path.set(path)
    
    def find_ffmpeg(self):
        # 在当前目录的ffmpeg子目录中查找
        local_path = os.path.join(os.getcwd(), "ffmpeg", "ffmpeg.exe")
        if os.path.exists(local_path):
            return local_path
        
        # 在系统路径中查找
        if shutil.which("ffmpeg"):
            return "ffmpeg"
        
        return None
    
    def log_message(self, message):
        self.log_area.configure(state='normal')
        self.log_area.insert(tk.END, message + "\n")
        self.log_area.see(tk.END)
        self.log_area.configure(state='disabled')
        self.root.update_idletasks()
    
    def sanitize_filename(self, name):
        """移除文件名中的非法字符"""
        return re.sub(r'[\\/*?:"<>|]', '_', name)
    
    def remove_header(self, input_path, output_path):
        """移除文件开头的9个字节"""
        try:
            with open(input_path, 'rb') as f_in:
                f_in.seek(9)  # 跳过前9个字节
                with open(output_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
            return True
        except Exception as e:
            self.log_message(f"文件头处理失败: {e}")
            return False
    
    def process_folder(self, folder_path, output_dir, filename_format, group_title=None):
        """处理单个视频文件夹"""
        json_path = os.path.join(folder_path, "videoInfo.json")
        
        if not os.path.exists(json_path):
            self.log_message(f"跳过: {os.path.basename(folder_path)} 未找到videoInfo.json")
            return False
        
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                video_info = json.load(f)
        except Exception as e:
            self.log_message(f"JSON解析失败: {e}")
            return False
        
        # 收集所有.m4s文件
        m4s_files = []
        for file in os.listdir(folder_path):
            if file.endswith('.m4s'):
                file_path = os.path.join(folder_path, file)
                m4s_files.append((file_path, os.path.getsize(file_path)))
        
        # 检查文件数量
        if len(m4s_files) != 2:
            self.log_message(f"跳过: 发现 {len(m4s_files)} 个.m4s文件，需要2个")
            return False
        
        # 通过文件大小区分音视频
        m4s_files.sort(key=lambda x: x[1])
        audio_file, video_file = m4s_files[0][0], m4s_files[1][0]
        
        # 生成文件名
        if filename_format == 'tabName':
            base_name = self.sanitize_filename(video_info.get('tabName', '未命名'))
        elif filename_format == 'title':
            base_name = self.sanitize_filename(video_info.get('title', '未命名'))
        elif filename_format == 'groupTitle':
            base_name = self.sanitize_filename(video_info.get('groupTitle', '未命名'))
        elif filename_format == 'p-tabName':
            base_name = f"{video_info.get('p', 0)}-{self.sanitize_filename(video_info.get('tabName', '未命名'))}"
        elif filename_format == 'p-title':
            base_name = f"{video_info.get('p', 0)}-{self.sanitize_filename(video_info.get('title', '未命名'))}"
        else:
            base_name = self.sanitize_filename(video_info.get('tabName', '未命名'))
        
        # 合集模式下的子目录处理
        if group_title:
            group_dir = os.path.join(output_dir, self.sanitize_filename(group_title))
            os.makedirs(group_dir, exist_ok=True)
            output_path = os.path.join(group_dir, f"{base_name}.mp4")
        else:
            output_path = os.path.join(output_dir, f"{base_name}.mp4")
        
        # 创建临时处理目录
        temp_dir = os.path.join(folder_path, "temp_process")
        os.makedirs(temp_dir, exist_ok=True)
        
        try:
            # 处理文件头
            processed_audio = os.path.join(temp_dir, "audio.m4s")
            processed_video = os.path.join(temp_dir, "video.m4s")
            if not self.remove_header(audio_file, processed_audio):
                return False
            if not self.remove_header(video_file, processed_video):
                return False
            
            # 执行FFmpeg合并
            cmd = [
                self.ffmpeg_path,
                "-i", processed_video,
                "-i", processed_audio,
                "-c", "copy",
                "-loglevel", "error",
                "-y",  # 覆盖已存在文件
                output_path
            ]
            
            self.log_message(f"开始处理: {base_name}")
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                self.log_message(f"✓ 成功: {os.path.basename(output_path)}")
                return True
            else:
                self.log_message(f"处理失败: {result.stderr}")
                return False
                
        except Exception as e:
            self.log_message(f"处理异常: {e}")
            return False
        finally:
            # 清理临时文件
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
    
    def start_processing(self):
        if not self.ffmpeg_path:
            messagebox.showerror("错误", "未找到FFmpeg! 请将ffmpeg.exe放在程序目录下的ffmpeg文件夹中")
            return
        
        input_dir = self.input_path.get()
        output_dir = self.output_path.get()
        mode = self.mode_var.get()
        filename_format = self.filename_format.get()
        recursive = self.recursive_var.get()
        
        if not input_dir or not os.path.isdir(input_dir):
            messagebox.showerror("错误", "请输入有效的输入目录")
            return
            
        if not output_dir:
            messagebox.showerror("错误", "请输入有效的输出目录")
            return
        
        # 清空日志
        self.log_area.configure(state='normal')
        self.log_area.delete(1.0, tk.END)
        self.log_area.configure(state='disabled')
        
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
        
        # 重置状态
        self.processing = True
        self.stop_requested = False
        
        # 在后台线程中处理
        processing_thread = threading.Thread(
            target=self.process_directories,
            args=(input_dir, output_dir, mode, filename_format, recursive)
        )
        processing_thread.daemon = True
        processing_thread.start()
    
    def stop_processing(self):
        if self.processing:
            self.stop_requested = True
            self.log_message("处理停止请求已发送...")
    
    def process_directories(self, input_dir, output_dir, mode, filename_format, recursive):
        """主处理函数"""
        self.log_message("开始扫描目录...")
        
        # 查找所有数字文件夹
        digit_folders = []
        for root, dirs, files in os.walk(input_dir):
            for d in dirs:
                if d.isdigit():
                    folder_path = os.path.join(root, d)
                    json_path = os.path.join(folder_path, "videoInfo.json")
                    if os.path.exists(json_path):
                        digit_folders.append(folder_path)
            
            if not recursive:
                break  # 不递归时只处理顶层目录
        
        total = len(digit_folders)
        if total == 0:
            self.log_message("未找到有效的视频文件夹")
            self.processing = False
            return
        
        self.log_message(f"找到 {total} 个视频文件夹")
        self.progress["maximum"] = total
        self.progress["value"] = 0
        
        # 合集模式分组处理
        if mode == "collection":
            collections = defaultdict(list)
            
            # 分组收集
            for folder_path in digit_folders:
                if self.stop_requested:
                    break
                    
                try:
                    json_path = os.path.join(folder_path, "videoInfo.json")
                    with open(json_path, 'r', encoding='utf-8') as f:
                        video_info = json.load(f)
                    
                    group_title = video_info.get('groupTitle', '未分组')
                    p_index = video_info.get('p', 0)
                    collections[group_title].append((p_index, folder_path))
                
                except Exception as e:
                    self.log_message(f"分组处理错误: {e}")
            
            # 分组处理
            processed = 0
            for group_title, folders in collections.items():
                if self.stop_requested:
                    break
                    
                self.log_message(f"处理合集: {group_title} ({len(folders)}个视频)")
                
                # 按p值排序
                folders.sort(key=lambda x: x[0])
                
                for p_index, folder_path in folders:
                    if self.stop_requested:
                        break
                        
                    success = self.process_folder(
                        folder_path, 
                        output_dir, 
                        filename_format,
                        group_title
                    )
                    processed += 1
                    self.progress["value"] = processed
                    self.root.update()
        
        # 通用模式处理
        else:
            processed = 0
            for folder_path in digit_folders:
                if self.stop_requested:
                    break
                    
                success = self.process_folder(
                    folder_path, 
                    output_dir, 
                    filename_format
                )
                processed += 1
                self.progress["value"] = processed
                self.root.update()
        
        if self.stop_requested:
            self.log_message("处理已停止")
        else:
            self.log_message(f"处理完成! 共处理 {processed}/{total} 个视频")
        
        self.processing = False

# 主程序入口
if __name__ == "__main__":
    root = tk.Tk()
    app = BiliVideoProcessor(root)
    root.mainloop()
