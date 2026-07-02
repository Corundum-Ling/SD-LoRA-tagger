"""
LoRA 自动打标 GUI - 基于 CustomTkinter
功能：配置、术语表生成、图片浏览、标签编辑、批量打标
"""

import os
import sys
import tkinter as tk
import customtkinter as ctk
from tkinter import filedialog, messagebox
from pathlib import Path
from PIL import Image
import json
import threading


def get_script_dir():
    """获取脚本目录"""
    if getattr(sys, 'frozen', False):
        # 打包后的临时目录
        return Path(sys._MEIPASS)
    else:
        # 开发环境
        return Path(__file__).parent

# 设置主题
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        # 窗口配置
        self.title("LoRA 自动打标工具")
        self.geometry("1200x800")
        self.minsize(1000, 600)
        
        # 数据
        self.current_dir = None
        self.image_list = []
        self.current_index = -1
        self.glossary = None
        
        # 配置文件路径（%APPDATA%）
        self.config_dir = Path(os.environ.get("APPDATA", "")) / "LoRA打标工具"
        self.config_file = self.config_dir / "config.json"
        # 默认配置
        self.config = {
            "api_url": "",
            "model": "",
            "trigger_word": "",
            "style": "hybrid",
            "language": "en",
            "max_tags": 100,
            "concurrency": 1,
            "skip_existing": True,
        }
        
        # 加载配置
        self.load_config()
        
        # 布局
        self.setup_ui()
        
        # 绑定键盘事件
        self.bind("<Left>", lambda e: self.prev_image())
        self.bind("<Right>", lambda e: self.next_image())
        self.bind("<Control-s>", lambda e: self.save_current_tag())
        
        # 关闭时保存配置
        self.protocol("WM_DELETE_WINDOW", self.on_close)
    
    
    def load_config(self):
        """加载配置"""
        if self.config_file.exists():
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                self.config.update(saved)
            except:
                pass
    
    def save_config(self):
        """保存配置"""
        try:
            self.config_dir.mkdir(parents=True, exist_ok=True)
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except:
            pass
    
    def on_close(self):
        """关闭时保存配置"""
        # 从UI读取当前配置
        self.config["trigger_word"] = self.trigger_entry.get()
        self.config["style"] = self.style_var.get()
        self.config["api_url"] = self.api_url_entry.get()
        self.config["model"] = self.model_entry.get()
        try:
            self.config["max_tags"] = int(self.max_tags_entry.get())
        except:
            pass
        try:
            self.config["concurrency"] = int(self.concurrency_entry.get())
        except:
            pass
        self.save_config()
        self.destroy()
    def setup_ui(self):
        """设置UI布局"""
        # 主网格布局
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # 左侧面板（延伸到底部）
        self.sidebar = ctk.CTkFrame(self, width=300, corner_radius=0)
        self.sidebar.grid(row=0, column=0, rowspan=2, sticky="nsew")
        self.sidebar.grid_propagate(False)
        
        # 右侧主区域
        self.main_frame = ctk.CTkFrame(self)
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(0, weight=1)
        
        # 底部操作栏（只在右侧）
        self.bottom_frame = ctk.CTkFrame(self, height=50)
        self.bottom_frame.grid(row=1, column=1, sticky="ew", padx=10, pady=(0, 10))
        
        # 初始化各区域
        self.setup_sidebar()
        self.setup_main_area()
        self.setup_bottom_bar()
    
    def setup_sidebar(self):
        """设置左侧配置面板"""
        # 标题
        title = ctk.CTkLabel(self.sidebar, text="配置", font=("Microsoft YaHei UI", 16, "bold"))
        title.pack(pady=10)
        
        # 图片目录
        dir_frame = ctk.CTkFrame(self.sidebar)
        dir_frame.pack(fill="x", padx=10, pady=5)
        
        ctk.CTkLabel(dir_frame, text="图片目录:", font=("Microsoft YaHei UI", 12)).pack(anchor="w")
        
        dir_select_frame = ctk.CTkFrame(dir_frame)
        dir_select_frame.pack(fill="x")
        
        self.dir_entry = ctk.CTkEntry(dir_select_frame, placeholder_text="选择图片文件夹...")
        self.dir_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        ctk.CTkButton(dir_select_frame, text="浏览", width=60, 
                      command=self.select_directory).pack(side="right")
        
        # 触发词
        trigger_frame = ctk.CTkFrame(self.sidebar)
        trigger_frame.pack(fill="x", padx=10, pady=5)
        
        ctk.CTkLabel(trigger_frame, text="触发词:", font=("Microsoft YaHei UI", 12)).pack(anchor="w")
        self.trigger_entry = ctk.CTkEntry(trigger_frame)
        self.trigger_entry.pack(fill="x")
        self.trigger_entry.insert(0, self.config["trigger_word"])
        
        # 术语表区域
        glossary_frame = ctk.CTkFrame(self.sidebar)
        glossary_frame.pack(fill="x", padx=10, pady=5)
        
        ctk.CTkLabel(glossary_frame, text="术语表:", font=("Microsoft YaHei UI", 12)).pack(anchor="w")
        
        ctk.CTkButton(glossary_frame, text="生成术语表", 
                      command=self.generate_glossary).pack(fill="x")
        
        self.glossary_status = ctk.CTkLabel(glossary_frame, text="自动匹配", text_color="gray",
                                            font=("Microsoft YaHei UI", 11))
        self.glossary_status.pack(anchor="w", pady=(5, 0))
        
        # 标签风格
        style_frame = ctk.CTkFrame(self.sidebar)
        style_frame.pack(fill="x", padx=10, pady=5)
        
        ctk.CTkLabel(style_frame, text="标签风格:", font=("Microsoft YaHei UI", 12)).pack(anchor="w")
        self.style_var = ctk.StringVar(value=self.config["style"])
        self.style_menu = ctk.CTkOptionMenu(style_frame, 
                                            values=["tags", "describe", "booru", "hybrid"],
                                            variable=self.style_var)
        self.style_menu.pack(fill="x")
        
        # 最大标签数和并发数
        params_frame = ctk.CTkFrame(self.sidebar)
        params_frame.pack(fill="x", padx=10, pady=5)
        
        params_row1 = ctk.CTkFrame(params_frame)
        params_row1.pack(fill="x", pady=2)
        
        ctk.CTkLabel(params_row1, text="最大标签:", font=("Microsoft YaHei UI", 11)).pack(side="left", padx=(0, 5))
        self.max_tags_entry = ctk.CTkEntry(params_row1, width=60)
        self.max_tags_entry.pack(side="left")
        self.max_tags_entry.insert(0, str(self.config["max_tags"]))
        
        ctk.CTkLabel(params_row1, text="并发:", font=("Microsoft YaHei UI", 11)).pack(side="left", padx=(10, 5))
        self.concurrency_entry = ctk.CTkEntry(params_row1, width=40)
        self.concurrency_entry.pack(side="left")
        self.concurrency_entry.insert(0, str(self.config["concurrency"]))
        
        # API 设置（可收起展开）
        self.api_expanded = False
        api_frame = ctk.CTkFrame(self.sidebar)
        api_frame.pack(fill="x", padx=10, pady=5)
        
        api_header = ctk.CTkFrame(api_frame)
        api_header.pack(fill="x")
        
        ctk.CTkLabel(api_header, text="API 设置", font=("Microsoft YaHei UI", 12, "bold")).pack(side="left")
        self.api_toggle_btn = ctk.CTkButton(api_header, text="▶", width=30,
                                            command=lambda: self.toggle_api(self._api_content))
        self.api_toggle_btn.pack(side="right")
        
        self._api_content = ctk.CTkFrame(api_frame)
        
        ctk.CTkLabel(self._api_content, text="API URL:", font=("Microsoft YaHei UI", 11)).pack(anchor="w")
        self.api_url_entry = ctk.CTkEntry(self._api_content)
        self.api_url_entry.pack(fill="x")
        self.api_url_entry.insert(0, self.config["api_url"])
        
        ctk.CTkLabel(self._api_content, text="模型名:", font=("Microsoft YaHei UI", 11)).pack(anchor="w")
        self.model_entry = ctk.CTkEntry(self._api_content)
        self.model_entry.pack(fill="x")
        self.model_entry.insert(0, self.config["model"])
        
        # 操作按钮
        action_frame = ctk.CTkFrame(self.sidebar)
        action_frame.pack(fill="x", padx=10, pady=20)
        
        ctk.CTkButton(action_frame, text="开始打标", 
                      command=self.start_captioning).pack(fill="x", pady=5)
        
        ctk.CTkButton(action_frame, text="停止", 
                      command=self.stop_captioning).pack(fill="x", pady=5)
    
    def toggle_api(self, content_frame):
        """收起/展开API设置"""
        if self.api_expanded:
            content_frame.pack_forget()
            self.api_toggle_btn.configure(text="▶")
            self.api_expanded = False
        else:
            content_frame.pack(fill="x", pady=(5, 0))
            self.api_toggle_btn.configure(text="▼")
            self.api_expanded = True
    
    
    def setup_main_area(self):
        """设置右侧主区域"""
        # 图片名称显示
        self.image_name_label = ctk.CTkLabel(self.main_frame, text="", font=("Arial", 12))
        self.image_name_label.pack(pady=(5, 0))
        
        # 图片显示区
        self.image_label = ctk.CTkLabel(self.main_frame, text="选择图片目录开始")
        self.image_label.pack(expand=True, fill="both")
        
        # 标签编辑区
        self.tag_textbox = ctk.CTkTextbox(self.main_frame, height=100)
        self.tag_textbox.pack(fill="x", pady=(10, 0))
        
        # 保存按钮和状态栏
        bottom_frame = ctk.CTkFrame(self.main_frame)
        bottom_frame.pack(fill="x", pady=5)
        
        self.save_button = ctk.CTkButton(bottom_frame, text="保存标签 (Ctrl+S)", 
                                         command=self.save_current_tag)
        self.save_button.pack(side="left", padx=5)
        
        # 打标状态显示
        self.caption_status = ctk.CTkLabel(bottom_frame, text="", text_color="gray")
        self.caption_status.pack(side="right", padx=5)
    
    def setup_bottom_bar(self):
        """设置底部操作栏 - 单行布局"""
        # 使用grid布局实现单行
        self.bottom_frame.grid_columnconfigure(0, weight=1)
        self.bottom_frame.grid_columnconfigure(4, weight=1)
        
        # 左侧进度条（反向：从右往左）
        self.progress_left_canvas = tk.Canvas(self.bottom_frame, height=20, highlightthickness=0, bg="#2b2b2b")
        self.progress_left_canvas.grid(row=0, column=0, sticky="ew", padx=(10, 5), pady=10)
        # 上一张按钮
        ctk.CTkButton(self.bottom_frame, text="←", width=40,
                      command=self.prev_image).grid(row=0, column=1, padx=5, pady=10)
        
        # 中间计数
        self.image_counter = ctk.CTkLabel(self.bottom_frame, text="0/0", font=("Microsoft YaHei UI", 13))
        self.image_counter.grid(row=0, column=2, padx=10, pady=10)
        
        # 下一张按钮
        ctk.CTkButton(self.bottom_frame, text="→", width=40,
                      command=self.next_image).grid(row=0, column=3, padx=5, pady=10)
        
        # 右侧进度条（正向：从左往右）
        self.progress_right_canvas = tk.Canvas(self.bottom_frame, height=20, highlightthickness=0, bg="#2b2b2b")
        self.progress_right_canvas.grid(row=0, column=4, sticky="ew", padx=(5, 10), pady=10)
    
    def _draw_progress(self, canvas, progress, reverse=False):
        """绘制圆角进度条"""
        canvas.delete("all")
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        r = min(8, h // 2)  # 圆角半径
        color = "#1f6aa5"
        bg = "#333333"
        
        def rounded_rect(x1, y1, x2, y2, fill):
            """绘制圆角矩形"""
            d = r * 2  # 直径
            # 四个角用oval绘制
            canvas.create_oval(x1, y1, x1+d, y1+d, fill=fill, outline="")
            canvas.create_oval(x2-d, y1, x2, y1+d, fill=fill, outline="")
            canvas.create_oval(x1, y2-d, x1+d, y2, fill=fill, outline="")
            canvas.create_oval(x2-d, y2-d, x2, y2, fill=fill, outline="")
            # 中间矩形填充
            canvas.create_rectangle(x1+r, y1, x2-r, y2, fill=fill, outline="")
            canvas.create_rectangle(x1, y1+r, x2, y2-r, fill=fill, outline="")
        
        # 背景
        rounded_rect(0, 0, w, h, bg)
        
        # 进度
        fill_width = int(w * progress)
        if fill_width > r*2:
            if reverse:
                x1, x2 = w - fill_width, w
            else:
                x1, x2 = 0, fill_width
            rounded_rect(x1, 0, x2, h, color)
    def select_directory(self):
        """选择图片目录"""
        path = filedialog.askdirectory()
        if path:
            self.current_dir = Path(path)
            self.dir_entry.delete(0, "end")
            self.dir_entry.insert(0, str(self.current_dir))
            self.load_images()
    

    def load_images(self):
        """加载目录中的图片"""
        if not self.current_dir:
            return
        
        image_exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
        self.image_list = sorted([
            f for f in self.current_dir.iterdir()
            if f.suffix.lower() in image_exts
        ])
        
        if self.image_list:
            self.current_index = 0
            self.show_current_image()
            self.update_counter()
    
    def show_current_image(self):
        """显示当前图片"""
        if not self.image_list or self.current_index < 0:
            return
        
        img_path = self.image_list[self.current_index]
        
        # 更新图片名称
        self.image_name_label.configure(text=img_path.name)
        
        # 加载并显示图片
        try:
            img = Image.open(img_path)
            # 计算缩放比例
            max_size = (600, 500)
            img.thumbnail(max_size, Image.Resampling.LANCZOS)
            
            # 转换为CTkImage
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
            self.image_label.configure(image=ctk_img, text="")
            self.image_label.image = ctk_img  # 保持引用
        except Exception as e:
            self.image_label.configure(image=None, text=f"加载失败: {e}")
        
        # 加载对应标签
        self.load_current_tag()
    
    def load_current_tag(self):
        """加载当前图片的标签"""
        if not self.image_list or self.current_index < 0:
            return
        
        img_path = self.image_list[self.current_index]
        txt_path = img_path.with_suffix(".txt")
        
        self.tag_textbox.delete("1.0", "end")
        
        if txt_path.exists():
            with open(txt_path, "r", encoding="utf-8") as f:
                self.tag_textbox.insert("1.0", f.read())
    
    def generate_glossary(self):
        """生成术语表"""
        # 选择参考图
        ref_path = filedialog.askopenfilename(
            title="选择参考图",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp")]
        )
        if not ref_path:
            return
        
        # 临时输出路径
        temp_path = str(Path(__file__).parent / "_temp_glossary.json")
        
        # 显示进度
        self.glossary_status.configure(text="正在生成...", text_color="yellow")
        self.update()
        
        # 在后台线程运行
        def run():
            try:
                script_dir = get_script_dir()
                
                if getattr(sys, 'frozen', False):
                    # 打包后：直接调用函数
                    sys.path.insert(0, str(script_dir))
                    # 设置环境变量
                    os.environ["CAPTION_API_URL"] = self.config["api_url"]
                    os.environ["CAPTION_MODEL"] = self.config["model"]
                    import generate_glossary
                    glossary = generate_glossary.generate_glossary(ref_path)
                    # 保存临时文件
                    with open(temp_path, "w", encoding="utf-8") as f:
                        json.dump(glossary, f, indent=2, ensure_ascii=False)
                    result_code = 0
                else:
                    # 开发环境：用subprocess
                    import subprocess
                    env = os.environ.copy()
                    env["CAPTION_API_URL"] = self.config["api_url"]
                    env["CAPTION_MODEL"] = self.config["model"]
                    result = subprocess.run(
                        [sys.executable, str(script_dir / "generate_glossary.py"), ref_path, temp_path],
                        capture_output=True, text=True, cwd=str(script_dir),
                        env=env
                    )
                    result_code = result.returncode
                
                # 检查文件是否生成成功（不依赖returncode）
                if Path(temp_path).exists():
                    with open(temp_path, "r", encoding="utf-8") as f:
                        glossary = json.load(f)
                    
                    # 弹出编辑窗口
                    self.after(0, lambda: self.show_glossary_editor(ref_path, glossary, temp_path))
                else:
                    error_msg = result.stderr or result.stdout or "未知错误"
                    self.after(0, lambda: messagebox.showerror("错误", f"生成失败:\n{error_msg}"))
                    self.after(0, lambda: self.glossary_status.configure(text="生成失败", text_color="red"))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("错误", f"生成失败: {e}"))
                self.after(0, lambda: self.glossary_status.configure(text="生成失败", text_color="red"))
        
        threading.Thread(target=run, daemon=True).start()
    
    def show_glossary_editor(self, ref_path, glossary, temp_path):
        """显示术语表编辑窗口"""
        editor = ctk.CTkToplevel(self)
        editor.title("编辑术语表")
        editor.geometry("800x650")
        editor.transient(self)
        editor.grab_set()
        
        # 左侧：参考图
        left_frame = ctk.CTkFrame(editor)
        left_frame.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(left_frame, text="参考图", font=("Arial", 14, "bold")).pack(pady=5)
        
        try:
            img = Image.open(ref_path)
            img.thumbnail((350, 400), Image.Resampling.LANCZOS)
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
            img_label = ctk.CTkLabel(left_frame, image=ctk_img, text="")
            img_label.image = ctk_img
            img_label.pack(pady=10)
        except Exception as e:
            ctk.CTkLabel(left_frame, text=f"图片加载失败: {e}").pack(pady=10)
        
        # 右侧：术语表编辑
        right_frame = ctk.CTkFrame(editor)
        right_frame.pack(side="right", fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkLabel(right_frame, text="术语表 (JSON)", font=("Arial", 14, "bold")).pack(pady=5)
        
        # JSON编辑区
        json_textbox = ctk.CTkTextbox(right_frame)
        json_textbox.pack(fill="both", expand=True, pady=5)
        json_textbox.insert("1.0", json.dumps(glossary, indent=2, ensure_ascii=False))
        
        # 文件名输入
        name_frame = ctk.CTkFrame(right_frame)
        name_frame.pack(fill="x", pady=5)
        
        ctk.CTkLabel(name_frame, text="保存为:").pack(side="left", padx=5)
        name_entry = ctk.CTkEntry(name_frame)
        name_entry.pack(side="left", fill="x", expand=True, padx=5)
        name_entry.insert(0, "glossary")
        ctk.CTkLabel(name_frame, text=".json").pack(side="left")
        
        # 按钮区
        btn_frame = ctk.CTkFrame(right_frame)
        btn_frame.pack(fill="x", pady=5)
        
        def confirm():
            try:
                # 解析JSON
                new_glossary = json.loads(json_textbox.get("1.0", "end-1c"))
                
                # 获取文件名
                filename = name_entry.get().strip()
                if not filename:
                    messagebox.showwarning("警告", "请输入文件名")
                    return
                if not filename.endswith(".json"):
                    filename += ".json"
                
                # 保存到图片目录（如果已选择）或项目目录
                save_dir = str(self.current_dir) if self.current_dir else str(Path(__file__).parent)
                output_path = str(Path(save_dir) / filename)
                with open(output_path, "w", encoding="utf-8") as f:
                    json.dump(new_glossary, f, indent=2, ensure_ascii=False)
                
                # 删除临时文件
                if Path(temp_path).exists():
                    Path(temp_path).unlink()
                
                # 更新当前术语表
                self.glossary = new_glossary
                self.glossary_status.configure(text=f"已加载: {filename}", text_color="green")
                
                editor.destroy()
                messagebox.showinfo("成功", f"术语表已保存: {filename}")
            except json.JSONDecodeError as e:
                messagebox.showerror("错误", f"JSON格式错误:\n{e}")
        
        ctk.CTkButton(btn_frame, text="确认", command=confirm).pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text="取消", command=editor.destroy).pack(side="left", padx=5)
    

    def start_captioning(self):
        """开始打标"""
        if not self.current_dir:
            messagebox.showwarning("警告", "请先选择图片目录")
            return
        
        # 更新配置
        self.config["trigger_word"] = self.trigger_entry.get()
        self.config["style"] = self.style_var.get()
        self.config["api_url"] = self.api_url_entry.get()
        self.config["model"] = self.model_entry.get()
        try:
            self.config["max_tags"] = int(self.max_tags_entry.get())
        except ValueError:
            self.config["max_tags"] = 100
        try:
            self.config["concurrency"] = int(self.concurrency_entry.get())
        except ValueError:
            self.config["concurrency"] = 1
        
        # 确认开始
        if not messagebox.askyesno("确认", f"开始打标？\n目录: {self.current_dir}\n风格: {self.config['style']}\n触发词: {self.config['trigger_word']}"):
            return
        
        # 在后台线程运行
        self._caption_proc = None
        
        def run():
            try:
                import sys
                import os
                script_dir = get_script_dir()
                
                self.after(0, lambda: self.caption_status.configure(text="打标中...", text_color="yellow"))
                
                if getattr(sys, 'frozen', False):
                    # 打包后：直接调用函数
                    sys.path.insert(0, str(script_dir))
                    import batch_caption
                    
                    # 临时修改配置
                    old_dir = batch_caption.IMAGE_DIR
                    old_api = batch_caption.API_URL
                    old_model = batch_caption.MODEL
                    old_style = batch_caption.STYLE
                    old_trigger = batch_caption.TRIGGER_WORD
                    old_max = batch_caption.MAX_TAGS
                    old_conc = batch_caption.CONCURRENCY
                    
                    batch_caption.IMAGE_DIR = str(self.current_dir)
                    batch_caption.API_URL = self.config["api_url"]
                    batch_caption.MODEL = self.config["model"]
                    batch_caption.STYLE = self.config["style"]
                    batch_caption.TRIGGER_WORD = self.config["trigger_word"]
                    batch_caption.MAX_TAGS = self.config["max_tags"]
                    batch_caption.CONCURRENCY = self.config["concurrency"]
                    
                    try:
                        batch_caption.main()
                        self.after(0, lambda: self.caption_status.configure(text="打标完成", text_color="green"))
                        self.after(0, self.show_current_image)
                    finally:
                        # 恢复配置
                        batch_caption.IMAGE_DIR = old_dir
                        batch_caption.API_URL = old_api
                        batch_caption.MODEL = old_model
                        batch_caption.STYLE = old_style
                        batch_caption.TRIGGER_WORD = old_trigger
                        batch_caption.MAX_TAGS = old_max
                        batch_caption.CONCURRENCY = old_conc
                else:
                    # 开发环境：用subprocess
                    import subprocess
                    
                    env = os.environ.copy()
                    env["PYTHONUNBUFFERED"] = "1"
                    env["CAPTION_API_URL"] = self.config["api_url"]
                    env["CAPTION_MODEL"] = self.config["model"]
                    env["CAPTION_STYLE"] = self.config["style"]
                    env["CAPTION_TRIGGER"] = self.config["trigger_word"]
                    env["CAPTION_MAX_TAGS"] = str(self.config["max_tags"])
                    env["CAPTION_CONCURRENCY"] = str(self.config["concurrency"])
                    
                    proc = subprocess.Popen(
                        [sys.executable, str(script_dir / "batch_caption.py"), str(self.current_dir)],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        text=True, cwd=str(script_dir),
                        env=env
                    )
                    self._caption_proc = proc
                
                # 实时读取输出
                while True:
                    if self._caption_proc is None:
                        proc.terminate()
                        break
                    line = proc.stdout.readline()
                    if not line and proc.poll() is not None:
                        break
                    if line:
                        line = line.strip()
                        if line and not line.startswith("-") and not line.startswith("="):
                            if "] " in line and line[0] == "[":
                                parts = line.split("] ")[1].split(" ", 1)
                                if len(parts) >= 2:
                                    status = parts[0]
                                    img_name = parts[1]
                                    if status == "PROCESSING":
                                        self.after(0, lambda n=img_name, l=line: self.update_caption_progress(n, l))
                                    elif status in ("OK", "FAIL", "SKIP"):
                                        self.after(0, lambda l=line: self.caption_status.configure(text=l, text_color="white"))
                            elif any(kw in line for kw in ["找到", "完成", "失败", "错误", "风格"]):
                                self.after(0, lambda l=line: self.caption_status.configure(text=l, text_color="white"))
                
                self._caption_proc = None
                
                if proc.returncode == 0:
                    self.after(0, lambda: self.caption_status.configure(text="打标完成", text_color="green"))
                    self.after(0, self.show_current_image)
                elif proc.returncode != -15:
                    self.after(0, lambda: self.caption_status.configure(text="打标失败", text_color="red"))
            except Exception as e:
                self.after(0, lambda: self.caption_status.configure(text=f"错误: {e}", text_color="red"))
        
        threading.Thread(target=run, daemon=True).start()
    

    
    
    def update_caption_progress(self, img_name, status_text):
        """更新打标进度"""
        self.caption_status.configure(text=status_text, text_color="white")
        # 更新进度条（从status_text解析进度）
        if "/" in status_text and "[" in status_text:
            try:
                parts = status_text.split("]")[0].strip("[").split("/")
                current = int(parts[0])
                total = int(parts[1])
                self.progress_bar.set(current / total)
            except:
                pass
    
    def stop_captioning(self):
        """停止打标"""
        if self._caption_proc:
            self._caption_proc = None  # 触发停止
            self.caption_status.configure(text="已停止", text_color="red")

    
    def save_current_tag(self):
        """保存当前标签"""
        if not self.image_list or self.current_index < 0:
            return
        
        img_path = self.image_list[self.current_index]
        txt_path = img_path.with_suffix(".txt")
        
        content = self.tag_textbox.get("1.0", "end-1c")
        
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(content)
        
        messagebox.showinfo("保存成功", f"标签已保存到 {txt_path.name}")
    
    def prev_image(self):
        """上一张图片"""
        if self.image_list and self.current_index > 0:
            self.current_index -= 1
            self.show_current_image()
            self.update_counter()
    
    def next_image(self):
        """下一张图片"""
        if self.image_list and self.current_index < len(self.image_list) - 1:
            self.current_index += 1
            self.show_current_image()
            self.update_counter()

    
    def update_counter(self):
        """更新图片计数器和进度条"""
        if self.image_list:
            self.image_counter.configure(text=f"{self.current_index + 1}/{len(self.image_list)}")
            progress = (self.current_index + 1) / len(self.image_list)
            # 左进度条（反向）
            self._left_progress = progress
            self._draw_progress(self.progress_left_canvas, progress, reverse=True)
            # 右进度条（正向）
            self._right_progress = progress
            self._draw_progress(self.progress_right_canvas, progress, reverse=False)
        else:
            self.image_counter.configure(text="0/0")
            self._left_progress = 0
            self._right_progress = 0
            self._draw_progress(self.progress_left_canvas, 0, reverse=True)
            self._draw_progress(self.progress_right_canvas, 0, reverse=False)
    


if __name__ == "__main__":
    app = App()
    app.mainloop()
