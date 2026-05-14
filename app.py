import os
import sys
import json
import uuid
import subprocess
import shutil
import zipfile
from datetime import datetime
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

# 获取基础路径（处理 PyInstaller 打包后的路径问题）
def get_base_path():
    """获取程序运行的基础路径"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后，使用 exe 所在目录
        return os.path.dirname(sys.executable)
    else:
        # 开发环境，使用脚本所在目录
        return os.path.dirname(os.path.abspath(__file__))

def get_resource_path(relative_path):
    """获取资源文件路径（用于读取打包的资源）"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后，使用临时目录
        base_path = sys._MEIPASS
    else:
        # 开发环境，使用脚本所在目录
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

CONFIG_FILE = os.path.join(get_base_path(), "projects_tree.json")

COLOR_LABELS = {
    "红色": "#ff4757", "橙色": "#ffa502", "黄色": "#ffd32a", "绿色": "#2ed573",
    "青色": "#1e90ff", "蓝色": "#3742fa", "紫色": "#a55eea", "粉色": "#ff6b81",
    "灰色": "#747d8c", "黑色": "#2f3542"
}

class ProjectTreeWidget(QTreeWidget):
    def __init__(self, project_manager=None):
        super().__init__()
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        # 直接保存对 ProjectManager 的引用
        self.project_manager = project_manager
    
    def dropEvent(self, event):
        super().dropEvent(event)
        # 直接调用 save_tree_order 方法
        if self.project_manager:
            self.project_manager.save_tree_order()

class ProjectListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setSelectionMode(QAbstractItemView.SingleSelection)

    def dropEvent(self, event):
        super().dropEvent(event)
        self.parent().save_order_from_list()

class ProjectManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("普罗杰梅特")
        self.setGeometry(100, 100, 950, 650)
        self.setStyleSheet("""QMainWindow{background:#1e1e2e;}""")
        
        # 确保图片目录存在（使用 exe 所在目录，而不是打包内部）
        self.image_dir = os.path.join(get_base_path(), "res", "images")
        os.makedirs(self.image_dir, exist_ok=True)
        
        # 设置窗口图标
        self.set_window_icon(self)
        
        self.data = self.load_config()
        # 恢复保存的项目顺序
        project_order = self.data.get("project_order", [])
        if project_order:
            # 创建项目ID到项目的映射
            project_map = {p["id"]: p for p in self.data["projects"]}
            # 按保存的顺序重新排列项目
            ordered = []
            for pid in project_order:
                if pid in project_map:
                    ordered.append(project_map[pid])
            # 保持其他未在顺序中的项目在后面（新添加的项目）
            other = [p for p in self.data["projects"] if p["id"] not in project_order]
            self.data["projects"] = ordered + other
            # 保存恢复后的顺序到文件
            self.save_config()
        
        self.current_cat_id = "__recent__"
        self.init_ui()
        self.refresh_tree()
        self.show_recent_projects()
        
        # 延迟加载分割器大小，确保窗口已经显示
        QTimer.singleShot(100, self.load_splitter_sizes)
    
    def set_window_icon(self, window):
        """为窗口设置图标"""
        # 使用 get_resource_path 获取图标路径（支持 PyInstaller 打包）
        icon_path = get_resource_path("res/icon.PNG")
        if os.path.exists(icon_path):
            window.setWindowIcon(QIcon(icon_path))
    
    def update_layout_button(self):
        """更新布局切换按钮文本"""
        if self.layout_mode == "list":
            self.btn_layout_toggle.setText("☰ 列表视图")
        else:
            self.btn_layout_toggle.setText("⊞ 网格视图")
    
    def toggle_layout(self):
        """切换布局模式"""
        if self.layout_mode == "list":
            self.layout_mode = "grid"
            self.set_grid_layout()
        else:
            self.layout_mode = "list"
            self.set_list_layout()
        
        # 保存布局模式
        self.data["layout_mode"] = self.layout_mode
        self.save_config()
        
        # 更新按钮文本
        self.update_layout_button()
        
        # 刷新列表
        self.refresh_list()
    
    def set_list_layout(self):
        """设置列表布局"""
        self.list.setViewMode(QListWidget.ListMode)
        self.list.setFlow(QListWidget.TopToBottom)
        self.list.setWrapping(False)
        self.list.setIconSize(QSize(0, 0))  # 列表模式下不使用图标大小
        self.list.setUniformItemSizes(False)
        self.list.setSpacing(0)
        self.list.setStyleSheet("""
            QListWidget{background:#1e1e2e;border:none;color:white;}
            QListWidget::item{height:90px;margin-bottom:2px;}
        """)
    
    def set_grid_layout(self):
        """设置网格布局"""
        self.list.setViewMode(QListWidget.IconMode)
        self.list.setFlow(QListWidget.LeftToRight)
        self.list.setWrapping(True)
        self.list.setUniformItemSizes(True)
        self.list.setSpacing(15)
        self.list.setStyleSheet("""
            QListWidget{background:#1e1e2e;border:none;color:white;}
            QListWidget::item{height:auto;margin-bottom:0px;}
        """)
        # 自动调整图标大小以适应窗口宽度
        self.adjust_grid_icon_size()
    
    def adjust_grid_icon_size(self):
        """根据窗口宽度自动调整网格图标大小"""
        if self.layout_mode != "grid":
            return
        
        # 获取可用宽度
        available_width = self.list.width()
        if available_width <= 0:
            return
        
        # 计算合适的列数
        min_item_width = 140  # 最小项目宽度
        spacing = 15  # 项目间距
        
        # 计算最大可能的列数
        max_columns = max(1, available_width // (min_item_width + spacing))
        
        # 计算实际的图标大小
        icon_size = (available_width - (max_columns - 1) * spacing) // max_columns
        icon_size = max(100, min(200, icon_size))  # 限制图标大小范围
        
        # 设置图标大小
        self.list.setIconSize(QSize(icon_size, icon_size))
    
    def resizeEvent(self, event):
        """窗口大小改变时的处理"""
        super().resizeEvent(event)
        # 调整网格布局的图标大小
        self.adjust_grid_icon_size()
    
    def import_image(self, source_path):
        """导入图片到本地目录"""
        if not source_path or not os.path.exists(source_path):
            return ""
        
        # 生成唯一文件名
        ext = os.path.splitext(source_path)[1]
        filename = f"{uuid.uuid4()}{ext}"
        dest_path = os.path.join(self.image_dir, filename)
        
        try:
            # 复制文件
            import shutil
            shutil.copy2(source_path, dest_path)
            # 返回相对路径（基于 exe 所在目录）
            return os.path.relpath(dest_path, get_base_path())
        except Exception:
            return ""
    
    def delete_image(self, image_path):
        """删除图片文件"""
        if not image_path:
            return
        
        # 转换为绝对路径（使用 exe 所在目录）
        abs_path = os.path.join(get_base_path(), image_path)
        
        if os.path.exists(abs_path):
            try:
                os.remove(abs_path)
            except Exception:
                pass

    def init_ui(self):
        self.main_split = QSplitter(Qt.Horizontal)
        self.main_split.setStyleSheet("QSplitter::handle{background:#333;width:2px;}")
        
        # 连接分割器大小改变信号
        self.main_split.splitterMoved.connect(self.save_splitter_sizes)

        # 左侧容器
        left_container = QWidget()
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)
        
        # 左侧上方按钮区域
        left_buttons = QWidget()
        left_buttons.setStyleSheet("background-color: #181825; border-bottom: 1px solid #333;")
        left_buttons_layout = QVBoxLayout(left_buttons)
        left_buttons_layout.setContentsMargins(10, 10, 10, 10)
        left_buttons_layout.setSpacing(8)
        
        self.btn_all_projects = QPushButton("📁 全部项目")
        self.btn_recent_projects = QPushButton("🕐 最近项目")
        
        for btn in [self.btn_all_projects, self.btn_recent_projects]:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #27273a;
                    color: #e0e0e0;
                    border: none;
                    border-radius: 6px;
                    padding: 10px 12px;
                    font-size: 14px;
                    text-align: left;
                }
                QPushButton:hover {
                    background-color: #353b48;
                }
                QPushButton:pressed {
                    background-color: #3b82f6;
                }
            """)
        
        left_buttons_layout.addWidget(self.btn_all_projects)
        left_buttons_layout.addWidget(self.btn_recent_projects)
        
        # 左侧树形分类
        self.tree = ProjectTreeWidget(project_manager=self)
        self.tree.setHeaderHidden(True)
        self.tree.setStyleSheet("""
            QTreeWidget {
                background-color: #181825;
                border: none;
                color: #e0e0e0;
                font-size: 14px;
            }
            QTreeWidget::item {
                padding: 8px;
                margin: 2px 4px;
                border-radius: 6px;
            }
            QTreeWidget::item:selected {
                background-color: #3b82f6;
            }
            QTreeWidget::item:hover {
                background-color: #27273a;
            }
        """)
        self.tree.itemSelectionChanged.connect(self.on_tree_click)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.tree_menu)
        self.tree.viewport().installEventFilter(self)

        left_layout.addWidget(left_buttons)
        left_layout.addWidget(self.tree)

        # 右侧
        right = QWidget()
        layout = QVBoxLayout(right)
        layout.setContentsMargins(14,14,14,14)
        layout.setSpacing(10)

        # 搜索和布局切换
        search_layout = QHBoxLayout()
        search_layout.setSpacing(10)
        
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍 搜索项目名称/路径")
        self.search.setStyleSheet("""
            QLineEdit{background:#27273a;color:white;border:none;border-radius:6px;padding:9px 12px;font-size:14px;}
        """)
        self.search.textChanged.connect(self.refresh_list)
        
        # 高级搜索按钮
        self.btn_advanced_search = QPushButton("🔍 高级")
        self.btn_advanced_search.setStyleSheet("""
            QPushButton{background:#27273a;color:white;border:none;border-radius:6px;padding:9px 12px;font-size:14px;}
            QPushButton:hover{background:#353b48;}
        """)
        self.btn_advanced_search.clicked.connect(self.show_advanced_search)
        
        # 搜索历史按钮
        self.btn_search_history = QPushButton("📜")
        self.btn_search_history.setStyleSheet("""
            QPushButton{background:#27273a;color:white;border:none;border-radius:6px;padding:9px 12px;font-size:14px;}
            QPushButton:hover{background:#353b48;}
        """)
        self.btn_search_history.clicked.connect(self.show_search_history)
        
        # 布局切换按钮
        self.layout_mode = self.data.get("layout_mode", "list")  # 默认列表布局
        self.btn_layout_toggle = QPushButton()
        self.update_layout_button()
        self.btn_layout_toggle.setStyleSheet("""
            QPushButton{background:#27273a;color:white;border:none;border-radius:6px;padding:9px 12px;font-size:14px;}
            QPushButton:hover{background:#353b48;}
        """)
        self.btn_layout_toggle.clicked.connect(self.toggle_layout)
        
        search_layout.addWidget(self.search)
        search_layout.addWidget(self.btn_advanced_search)
        search_layout.addWidget(self.btn_search_history)
        search_layout.addWidget(self.btn_layout_toggle)

        # 项目统计信息
        stats_layout = QHBoxLayout()
        stats_layout.setContentsMargins(0, 10, 0, 10)
        stats_layout.setSpacing(20)
        
        self.stats_total = QLabel("总项目：0")
        self.stats_recent = QLabel("最近新增：0")
        self.stats_current = QLabel("当前分类：0")
        
        for label in [self.stats_total, self.stats_recent, self.stats_current]:
            label.setStyleSheet("color:#a0a0c0;font-size:13px;")
        
        stats_layout.addWidget(self.stats_total)
        stats_layout.addWidget(self.stats_recent)
        stats_layout.addWidget(self.stats_current)
        stats_layout.addStretch()

        # 按钮
        btn_bar = QHBoxLayout()
        btn_bar.setSpacing(8)
        self.btn_add_cat = QPushButton("📁 新建分类")
        self.btn_add_proj = QPushButton("➕ 添加项目")
        self.btn_label_assign = QPushButton("🏷️ 标签分配")
        self.btn_export = QPushButton("💾 导出备份")
        self.btn_import = QPushButton("📂 导入备份")
        
        # 排序按钮
        self.btn_sort = QPushButton("🔃 排序")
        self.btn_sort_menu = QMenu()
        self.btn_sort_menu.addAction("默认排序（拖拽）").triggered.connect(lambda: self.sort_projects("default"))
        self.btn_sort_menu.addAction("按名称升序").triggered.connect(lambda: self.sort_projects("name_asc"))
        self.btn_sort_menu.addAction("按名称降序").triggered.connect(lambda: self.sort_projects("name_desc"))
        self.btn_sort_menu.addAction("按颜色").triggered.connect(lambda: self.sort_projects("color"))
        self.btn_sort_menu.addAction("按路径").triggered.connect(lambda: self.sort_projects("path"))
        self.btn_sort.setMenu(self.btn_sort_menu)
        
        # 软件库按钮
        self.btn_software = QPushButton("💻 软件库")
        
        for b in [self.btn_add_cat, self.btn_add_proj, self.btn_label_assign, self.btn_export, self.btn_import, self.btn_sort, self.btn_software]:
            b.setStyleSheet("""
                QPushButton{background:#3b82f6;color:white;border:none;border-radius:6px;padding:8px 14px;font-size:14px;}
                QPushButton:hover{background:#4f96ff;}
            """)
        btn_bar.addWidget(self.btn_add_cat)
        btn_bar.addWidget(self.btn_add_proj)
        btn_bar.addWidget(self.btn_label_assign)
        btn_bar.addWidget(self.btn_sort)
        btn_bar.addWidget(self.btn_import)
        btn_bar.addWidget(self.btn_export)
        btn_bar.addWidget(self.btn_software)
        btn_bar.addStretch()

        # 项目列表（支持拖拽）
        self.list = ProjectListWidget()
        self.list.setStyleSheet("""
            QListWidget{background:#1e1e2e;border:none;color:white;}
            QListWidget::item{height:64px;margin-bottom:6px;}
        """)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.item_menu)
        self.list.itemDoubleClicked.connect(self.open_item_folder)
        
        # 根据保存的模式设置初始布局
        if self.layout_mode == "grid":
            self.set_grid_layout()
        else:
            self.set_list_layout()

        layout.addLayout(search_layout)
        layout.addLayout(stats_layout)
        layout.addLayout(btn_bar)
        layout.addWidget(self.list)
        self.main_split.addWidget(left_container)
        self.main_split.addWidget(right)
        self.setCentralWidget(self.main_split)

        self.btn_add_cat.clicked.connect(self.add_category)
        self.btn_add_proj.clicked.connect(lambda: self.add_project(self.current_cat_id))
        self.btn_label_assign.clicked.connect(self.assign_color_labels)
        self.btn_export.clicked.connect(self.export_all)
        self.btn_import.clicked.connect(self.import_all)
        self.btn_software.clicked.connect(self.manage_softwares)
        
        # 连接左侧按钮信号
        self.btn_all_projects.clicked.connect(self.show_all_projects)
        self.btn_recent_projects.clicked.connect(self.show_recent_projects)

    # ========== 数据 ==========
    def load_config(self):
        print(f"加载配置文件: {CONFIG_FILE}")
        if not os.path.exists(CONFIG_FILE):
            print("配置文件不存在，创建默认配置")
            return {
                "categories": [{"id": str(uuid.uuid4()), "name": "默认分类", "parent": None}],
                "projects": [],
                "associated_softwares": [],  # 关联软件库
                "development_softwares": [],  # 开发软件库
                "project_order": [],
                "splitter_sizes": [260, 690],
                "layout_mode": "list",
                "color_labels": {}
            }
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        print(f"加载配置成功，分类数量: {len(data.get('categories', []))}")
        # 确保有默认的 layout_mode
        if "layout_mode" not in data:
            data["layout_mode"] = "list"
        # 确保有颜色标签映射
        if "color_labels" not in data:
            data["color_labels"] = {}
        # 确保有项目顺序
        if "project_order" not in data:
            data["project_order"] = []
        # 确保有关联软件库
        if "associated_softwares" not in data:
            data["associated_softwares"] = []
        # 确保有开发软件库
        if "development_softwares" not in data:
            data["development_softwares"] = []
        # 确保每个项目都有软件关联字段
        for project in data.get("projects", []):
            if "softwares" not in project:
                project["softwares"] = []
            if "development_softwares" not in project:
                project["development_softwares"] = []
        return data

    def save_config(self):
        try:
            print(f"保存配置文件: {CONFIG_FILE}")
            print(f"保存分类数量: {len(self.data.get('categories', []))}")
            print(f"分类顺序: {[cat['name'] for cat in self.data.get('categories', [])]}")
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            print("保存配置成功")
        except Exception as e:
            print(f"保存配置失败: {e}")
            import traceback
            traceback.print_exc()
    
    def load_splitter_sizes(self):
        if "splitter_sizes" in self.data:
            self.main_split.setSizes(self.data["splitter_sizes"])
        else:
            self.main_split.setSizes([260, 690])
    
    def save_splitter_sizes(self):
        self.data["splitter_sizes"] = self.main_split.sizes()
        self.save_config()
    
    def closeEvent(self, event):
        self.save_splitter_sizes()
        event.accept()
    
    def show_all_projects(self):
        """显示全部项目"""
        self.current_cat_id = "__all__"
        self.tree.clearSelection()
        self.refresh_list()
        self.update_stats()
    
    def show_recent_projects(self):
        """显示最近项目"""
        self.current_cat_id = "__recent__"
        self.tree.clearSelection()
        self.refresh_list()
        self.update_stats()
    
    def update_stats(self):
        """更新项目统计信息"""
        from datetime import datetime, timedelta
        
        # 总项目数
        total_count = len(self.data["projects"])
        self.stats_total.setText(f"总项目：{total_count}")
        
        # 最近新增数（7天内）
        recent_count = 0
        now = datetime.now()
        for p in self.data["projects"]:
            created_at = p.get("created_at", "")
            if created_at:
                try:
                    proj_date = datetime.fromisoformat(created_at)
                    if (now - proj_date).days <= 7:
                        recent_count += 1
                except:
                    pass
        self.stats_recent.setText(f"最近新增：{recent_count}")
        
        # 当前分类项目数
        if self.current_cat_id == "__recent__":
            self.stats_current.setText("当前分类：最近10个")
        elif self.current_cat_id:
            current_count = len([p for p in self.data["projects"] if p["cat_id"] == self.current_cat_id])
            cat_name = next((c["name"] for c in self.data["categories"] if c["id"] == self.current_cat_id), "当前分类")
            self.stats_current.setText(f"{cat_name}：{current_count}")
        else:
            self.stats_current.setText("当前分类：全部")
    
    def refresh_list_all(self):
        """刷新全部项目列表"""
        self.list.clear()
        kw = self.search.text().lower()
        for p in self.data["projects"]:
            if kw and kw not in p["name"].lower() and kw not in p["path"].lower():
                continue
            self._add_item_widget(p, kw)
    
    def refresh_list_recent(self):
        """刷新最近项目列表（最近10个）"""
        self.list.clear()
        kw = self.search.text().lower()
        # 按创建时间排序，最新的在前
        sorted_projects = sorted(
            self.data["projects"],
            key=lambda x: x.get("created_at", ""),
            reverse=True
        )[:10]  # 只取前10个
        for p in sorted_projects:
            if kw and kw not in p["name"].lower() and kw not in p["path"].lower():
                continue
            self._add_item_widget(p, kw)

    # ========== 左侧分类 ==========
    def refresh_tree(self):
        self.tree.clear()
        nodes = {}
        for c in self.data["categories"]:
            item = QTreeWidgetItem([c["name"]])
            nodes[c["id"]] = item
            item.setData(0, Qt.UserRole, c["id"])
        for c in self.data["categories"]:
            if c["parent"] is None:
                self.tree.addTopLevelItem(nodes[c["id"]])
            elif c["parent"] in nodes:
                nodes[c["parent"]].addChild(nodes[c["id"]])
        self.tree.expandAll()

    def on_tree_click(self):
        item = self.tree.currentItem()
        self.current_cat_id = item.data(0, Qt.UserRole) if item else None
        self.refresh_list()
        self.update_stats()
    
    def save_tree_order(self):
        try:
            def update_category_parent(item, parent_id=None):
                cat_id = item.data(0, Qt.UserRole)
                for cat in self.data["categories"]:
                    if cat["id"] == cat_id:
                        cat["parent"] = parent_id
                        break
                for i in range(item.childCount()):
                    update_category_parent(item.child(i), cat_id)
            
            # 更新所有分类的父子关系
            for i in range(self.tree.topLevelItemCount()):
                root_item = self.tree.topLevelItem(i)
                update_category_parent(root_item, None)
            
            # 收集新的顺序
            def collect_tree_order(item):
                order = []
                for i in range(item.childCount()):
                    child = item.child(i)
                    cat_id = child.data(0, Qt.UserRole)
                    order.append(cat_id)
                    order.extend(collect_tree_order(child))
                return order
            
            root_order = []
            for i in range(self.tree.topLevelItemCount()):
                root_item = self.tree.topLevelItem(i)
                cat_id = root_item.data(0, Qt.UserRole)
                root_order.append(cat_id)
                root_order.extend(collect_tree_order(root_item))
            
            # 重新排序分类，但保留所有分类（包括可能未被遍历到的）
            ordered_categories = []
            for cat_id in root_order:
                cat = next((c for c in self.data["categories"] if c["id"] == cat_id), None)
                if cat:
                    ordered_categories.append(cat)
            
            # 添加任何未被包含的分类（防止数据丢失）
            existing_ids = set(root_order)
            for cat in self.data["categories"]:
                if cat["id"] not in existing_ids:
                    ordered_categories.append(cat)
            
            # 保存到数据中
            self.data["categories"] = ordered_categories
            
            # 保存配置
            self.save_config()
            
            # 调试信息
            print(f"保存分类顺序成功，共 {len(ordered_categories)} 个分类")
            print(f"分类顺序: {[cat['name'] for cat in ordered_categories]}")
            print(f"配置文件路径: {CONFIG_FILE}")
            
        except Exception as e:
            print(f"保存分类顺序失败: {e}")
            import traceback
            traceback.print_exc()

    # ========== 搜索功能 ==========
    def show_advanced_search(self):
        """显示高级搜索对话框"""
        d = QDialog(self)
        d.setWindowTitle("高级搜索")
        d.setFixedSize(450, 400)
        self.set_window_icon(d)
        d.setStyleSheet("""
            QDialog {
                background-color: #2f3542;
            }
            QLabel {
                color: #e0e0e0;
                font-size: 14px;
            }
            QLineEdit, QTextEdit {
                background-color: #27273a;
                color: white;
                border: 1px solid #555;
                border-radius: 6px;
                padding: 8px;
                font-size: 14px;
            }
            QComboBox {
                background-color: #27273a;
                color: white;
                border: 1px solid #555;
                border-radius: 6px;
                padding: 8px;
                font-size: 14px;
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid white;
                width: 0;
                height: 0;
            }
            QComboBox QAbstractItemView {
                background-color: #27273a;
                color: white;
                border: 1px solid #555;
                selection-background-color: #3b82f6;
                selection-color: white;
            }
            QPushButton {
                background-color: #3b82f6;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 20px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #4f96ff;
            }
        """)
        
        layout = QVBoxLayout(d)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # 关键词
        kw_layout = QHBoxLayout()
        kw_layout.addWidget(QLabel("关键词："))
        kw_input = QLineEdit()
        kw_input.setPlaceholderText("搜索名称、路径、备注...")
        kw_layout.addWidget(kw_input)
        layout.addLayout(kw_layout)
        
        # 颜色标签筛选
        color_layout = QHBoxLayout()
        color_layout.addWidget(QLabel("颜色标签："))
        color_combo = QComboBox()
        # 添加"全部"选项
        color_combo.addItem("全部", "")
        # 添加带颜色图标的选项
        for name, code in COLOR_LABELS.items():
            label_text = self.data.get("color_labels", {}).get(code, name)
            # 创建圆形颜色图标
            pixmap = QPixmap(16, 16)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setBrush(QColor(code))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(0, 0, 16, 16)
            painter.end()
            color_combo.addItem(QIcon(pixmap), label_text, code)
        color_layout.addWidget(color_combo)
        layout.addLayout(color_layout)
        
        # 分类筛选
        cat_layout = QHBoxLayout()
        cat_layout.addWidget(QLabel("分类："))
        cat_combo = QComboBox()
        cat_combo.addItem("全部", "")
        cat_combo.addItem("最近项目", "__recent__")
        for cat in self.data["categories"]:
            cat_combo.addItem(cat["name"], cat["id"])
        cat_layout.addWidget(cat_combo)
        layout.addLayout(cat_layout)
        
        # 时间范围
        time_layout = QHBoxLayout()
        time_layout.addWidget(QLabel("创建时间："))
        time_combo = QComboBox()
        time_combo.addItem("全部时间", "")
        time_combo.addItem("最近1天", "1d")
        time_combo.addItem("最近7天", "7d")
        time_combo.addItem("最近30天", "30d")
        time_layout.addWidget(time_combo)
        layout.addLayout(time_layout)
        
        layout.addStretch()
        
        # 按钮
        btn_layout = QHBoxLayout()
        clear_btn = QPushButton("清除")
        search_btn = QPushButton("搜索")
        
        def do_search():
            # 保存搜索条件
            self.advanced_search_filters = {
                "keyword": kw_input.text().strip(),
                "color": color_combo.currentData(),
                "category": cat_combo.currentData(),
                "time_range": time_combo.currentData()
            }
            # 保存搜索历史
            self.add_search_history(kw_input.text().strip())
            # 应用搜索
            self.apply_advanced_search()
            d.accept()
        
        def clear_filters():
            kw_input.clear()
            color_combo.setCurrentIndex(0)
            cat_combo.setCurrentIndex(0)
            time_combo.setCurrentIndex(0)
            self.advanced_search_filters = {}
            self.search.clear()
            self.refresh_list()
        
        search_btn.clicked.connect(do_search)
        clear_btn.clicked.connect(clear_filters)
        
        btn_layout.addStretch()
        btn_layout.addWidget(clear_btn)
        btn_layout.addWidget(search_btn)
        layout.addLayout(btn_layout)
        
        d.exec()
    
    def apply_advanced_search(self):
        """应用高级搜索筛选"""
        filters = getattr(self, 'advanced_search_filters', {})
        kw = filters.get("keyword", "").lower()
        color_filter = filters.get("color", "")
        cat_filter = filters.get("category", "")
        time_filter = filters.get("time_range", "")
        
        self.list.clear()
        
        # 确定搜索的项目列表
        if cat_filter == "__recent__":
            projects = sorted(
                self.data["projects"],
                key=lambda x: x.get("created_at", ""),
                reverse=True
            )[:10]
        elif cat_filter:
            projects = [p for p in self.data["projects"] if p["cat_id"] == cat_filter]
        else:
            projects = self.data["projects"]
        
        from datetime import datetime, timedelta
        
        for p in projects:
            # 关键词筛选
            if kw and kw not in p["name"].lower() and kw not in p["path"].lower() and kw not in p.get("remark", "").lower():
                continue
            
            # 颜色筛选
            if color_filter and p.get("color") != color_filter:
                continue
            
            # 时间筛选
            if time_filter:
                created_at = p.get("created_at", "")
                if created_at:
                    try:
                        proj_date = datetime.fromisoformat(created_at)
                        now = datetime.now()
                        if time_filter == "1d" and (now - proj_date).days > 1:
                            continue
                        elif time_filter == "7d" and (now - proj_date).days > 7:
                            continue
                        elif time_filter == "30d" and (now - proj_date).days > 30:
                            continue
                    except:
                        pass
            
            self._add_item_widget(p, kw)
    
    def add_search_history(self, keyword):
        """添加搜索历史"""
        if not keyword:
            return
        if "search_history" not in self.data:
            self.data["search_history"] = []
        # 去重并移到最前
        if keyword in self.data["search_history"]:
            self.data["search_history"].remove(keyword)
        self.data["search_history"].insert(0, keyword)
        # 只保留最近10个
        self.data["search_history"] = self.data["search_history"][:10]
        self.save_config()
    
    def show_search_history(self):
        """显示搜索历史菜单"""
        menu = QMenu()
        history = self.data.get("search_history", [])
        
        if not history:
            no_history = menu.addAction("无搜索历史")
            no_history.setEnabled(False)
        else:
            for kw in history:
                action = menu.addAction(kw)
                action.triggered.connect(lambda checked, k=kw: self.search.setText(k))
            menu.addSeparator()
            clear_action = menu.addAction("清除历史")
            clear_action.triggered.connect(self.clear_search_history)
        
        menu.exec(self.btn_search_history.mapToGlobal(self.btn_search_history.rect().bottomLeft()))
    
    def clear_search_history(self):
        """清除搜索历史"""
        self.data["search_history"] = []
        self.save_config()
    
    def eventFilter(self, obj, event):
        if obj == self.tree.viewport() and event.type() == QEvent.MouseButtonPress:
            if event.button() == Qt.LeftButton:
                item = self.tree.itemAt(event.pos())
                if item is None:
                    self.tree.clearSelection()
                    self.current_cat_id = None
                    self.refresh_list()
        return super().eventFilter(obj, event)

    # ========== 右侧项目 ==========
    def refresh_list(self):
        # 处理特殊模式
        if self.current_cat_id == "__all__":
            self.refresh_list_all()
            return
        elif self.current_cat_id == "__recent__":
            self.refresh_list_recent()
            return
        
        self.list.clear()
        kw = self.search.text().lower()
        for p in self.data["projects"]:
            if p["cat_id"] != self.current_cat_id:
                continue
            if kw and kw not in p["name"].lower() and kw not in p["path"].lower():
                continue
            self._add_item_widget(p, kw)

    def highlight_text(self, text, keyword):
        """高亮显示关键词"""
        if not keyword:
            return text
        keyword_lower = keyword.lower()
        text_lower = text.lower()
        if keyword_lower not in text_lower:
            return text
        
        # 找到所有匹配位置
        result = []
        last_end = 0
        start = 0
        while True:
            idx = text_lower.find(keyword_lower, start)
            if idx == -1:
                break
            # 添加非匹配部分
            result.append(text[last_end:idx])
            # 添加高亮匹配部分
            result.append(f'<span style="background-color:#ff6b6b;color:white;padding:1px 2px;border-radius:3px;">{text[idx:idx+len(keyword)]}</span>')
            last_end = idx + len(keyword)
            start = last_end
        # 添加剩余部分
        result.append(text[last_end:])
        return ''.join(result)
    
    def _add_item_widget(self, proj, highlight_kw=""):
        item = QListWidgetItem()
        
        if self.layout_mode == "grid":
            # 网格布局：使用自定义 widget
            w = QWidget()
            w.setStyleSheet("QWidget{background:#27273a;border-radius:10px;padding:10px;}")
            lay = QVBoxLayout(w)
            lay.setContentsMargins(10, 10, 10, 10)
            lay.setSpacing(8)
            lay.setAlignment(Qt.AlignCenter)
            
            # 封面图片
            cover_label = QLabel()
            cover_label.setFixedSize(120, 120)
            cover_label.setStyleSheet("""
                QLabel {
                    background-color: #1e1e2e;
                    border-radius: 10px;
                    border: 1px solid #333;
                }
            """)
            cover_label.setCursor(Qt.PointingHandCursor)
            
            # 加载封面图片
            cover_path = proj.get("cover", "")
            has_cover = False
            if cover_path:
                abs_cover_path = os.path.join(get_base_path(), cover_path)
                if os.path.exists(abs_cover_path):
                    pixmap = QPixmap(abs_cover_path)
                    if not pixmap.isNull():
                        has_cover = True
                        scaled_pixmap = pixmap.scaled(120, 120, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                        cover_label.setPixmap(scaled_pixmap)
            
            if not has_cover:
                cover_label.setText("📁")
                cover_label.setStyleSheet("""
                    QLabel {
                        background-color: #1e1e2e;
                        border-radius: 10px;
                        border: 1px solid #333;
                        color: #a0a0c0;
                        font-size: 56px;
                        qproperty-alignment: AlignCenter;
                    }
                """)
            
            # 为封面添加点击事件
            def on_cover_click(event):
                if has_cover and cover_path:
                    self.show_full_image(cover_path)
            cover_label.mousePressEvent = on_cover_click
            
            # 项目名称和颜色标签
            name_layout = QHBoxLayout()
            name_layout.setAlignment(Qt.AlignCenter)
            name_layout.setSpacing(4)
            
            # 颜色指示点
            dot = QLabel()
            dot.setFixedSize(12, 12)
            dot.setStyleSheet(f"background:{proj['color']};border-radius:6px;")
            # 悬停显示颜色标签文字
            color_label_text = self.data.get("color_labels", {}).get(proj['color'], "")
            if color_label_text:
                dot.setToolTip(color_label_text)
            
            # 项目名称 - 固定宽度，显示前面文字（支持高亮）
            display_name = self.highlight_text(proj["name"], highlight_kw)
            name = QLabel()
            name.setTextFormat(Qt.RichText)
            name.setText(display_name)
            name.setFixedWidth(110)
            name.setStyleSheet("""
                font-size:13px;
                font-weight:bold;
                color:white;
            """)
            name.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            
            name_layout.addWidget(dot)
            name_layout.addWidget(name)
            
            lay.addWidget(cover_label, alignment=Qt.AlignCenter)
            lay.addLayout(name_layout)
            
            # 显示创建时间
            created_at = proj.get("created_at", "")
            time_text = ""
            if created_at:
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(created_at)
                    time_text = dt.strftime("%Y-%m-%d")
                except:
                    time_text = created_at
            if time_text:
                time_label = QLabel(time_text)
                time_label.setStyleSheet("font-size:10px;color:#666699;")
                time_label.setAlignment(Qt.AlignCenter)
                lay.addWidget(time_label)
            
            item.setData(Qt.UserRole, proj)
            item.setSizeHint(QSize(160, 185))
            self.list.addItem(item)
            self.list.setItemWidget(item, w)
        else:
            # 列表布局：详细信息
            w = QWidget()
            w.setStyleSheet("QWidget{background:#27273a;border-radius:8px;padding:10px;}")
            lay = QHBoxLayout(w)
            lay.setContentsMargins(12,8,12,8)
            lay.setSpacing(10)

            # 封面图片
            cover_label = QLabel()
            cover_label.setFixedSize(72, 72)
            cover_label.setStyleSheet("""
                QLabel {
                    background-color: #1e1e2e;
                    border-radius: 8px;
                    border: 1px solid #333;
                }
            """)
            cover_label.setCursor(Qt.PointingHandCursor)

            # 加载封面图片
            cover_path = proj.get("cover", "")
            has_cover = False
            if cover_path:
                abs_cover_path = os.path.join(get_base_path(), cover_path)
                if os.path.exists(abs_cover_path):
                    pixmap = QPixmap(abs_cover_path)
                    if not pixmap.isNull():
                        has_cover = True
                        scaled_pixmap = pixmap.scaled(72, 72, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                        cover_label.setPixmap(scaled_pixmap)
            if not has_cover:
                cover_label.setText("📁")
                cover_label.setStyleSheet("""
                    QLabel {
                        background-color: #1e1e2e;
                        border-radius: 8px;
                        border: 1px solid #333;
                        color: #a0a0c0;
                        font-size: 32px;
                        qproperty-alignment: AlignCenter;
                    }
                """)

            # 为封面添加点击事件
            def on_cover_click(event):
                if has_cover and cover_path:
                    self.show_full_image(cover_path)
            cover_label.mousePressEvent = on_cover_click

            # 颜色指示点
            dot = QLabel()
            dot.setFixedSize(14,14)
            dot.setStyleSheet(f"background:{proj['color']};border-radius:7px;")
            # 悬停显示颜色标签文字
            color_label_text = self.data.get("color_labels", {}).get(proj['color'], "")
            if color_label_text:
                dot.setToolTip(color_label_text)

            v = QVBoxLayout()
            v.setSpacing(2)
            # 项目名称（支持高亮）
            display_name = self.highlight_text(proj["name"], highlight_kw)
            name = QLabel()
            name.setTextFormat(Qt.RichText)
            name.setText(display_name)
            name.setStyleSheet("font-size:14px;font-weight:bold;color:white;")
            name.setWordWrap(False)
            # 显示备注，如果没有备注则显示"无备注"（支持高亮）
            remark_text = proj.get("remark", "").strip()
            if not remark_text:
                remark_text = "无备注"
            display_remark = self.highlight_text(remark_text, highlight_kw)
            remark_label = QLabel()
            remark_label.setTextFormat(Qt.RichText)
            remark_label.setText(display_remark)
            remark_label.setStyleSheet("font-size:12px;color:#a0a0c0;")
            # 鼠标悬停显示文件路径
            remark_label.setToolTip(proj["path"])
            
            v.addWidget(name)
            v.addWidget(remark_label)
            
            # 显示创建时间
            created_at = proj.get("created_at", "")
            time_text = ""
            if created_at:
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(created_at)
                    time_text = dt.strftime("%Y-%m-%d %H:%M")
                except:
                    time_text = created_at
            if time_text:
                time_label = QLabel(time_text)
                time_label.setStyleSheet("font-size:11px;color:#666699;")
                v.addWidget(time_label)

            lay.addWidget(cover_label)
            lay.addWidget(dot)
            lay.addLayout(v)
            lay.addStretch()

            item.setData(Qt.UserRole, proj)
            item.setSizeHint(w.sizeHint())
            self.list.addItem(item)
            self.list.setItemWidget(item, w)

    def show_full_image(self, image_path):
        """显示完整图片"""
        abs_image_path = os.path.join(get_base_path(), image_path)
        
        if not os.path.exists(abs_image_path):
            return
        
        # 查找项目
        proj = None
        for p in self.data["projects"]:
            if p.get("cover") == image_path:
                proj = p
                break
        
        dialog = QDialog(self)
        dialog.setWindowTitle("查看封面")
        dialog.setStyleSheet("background-color: #1e1e2e;")
        self.set_window_icon(dialog)
        
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # 图片标签
        image_label = QLabel()
        image_label.setAlignment(Qt.AlignCenter)
        
        # 加载原始图片
        pixmap = QPixmap(abs_image_path)
        if not pixmap.isNull():
            # 获取屏幕尺寸，限制最大显示尺寸
            screen = QApplication.primaryScreen().availableGeometry()
            max_width = min(screen.width() - 100, 800)
            max_height = min(screen.height() - 100, 600)
            
            # 按比例缩放
            scaled_pixmap = pixmap.scaled(max_width, max_height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            image_label.setPixmap(scaled_pixmap)
        
        # 按钮布局
        btn_layout = QHBoxLayout()
        
        # 更换图片按钮
        if proj:
            change_btn = QPushButton("更换图片")
            change_btn.setStyleSheet("""
                QPushButton {
                    background-color: #27273a;
                    color: #e0e0e0;
                    border: none;
                    border-radius: 6px;
                    padding: 10px 20px;
                    font-size: 14px;
                }
                QPushButton:hover {
                    background-color: #353b48;
                }
            """)
            
            def change_image():
                new_path, _ = QFileDialog.getOpenFileName(self, "选择新封面图片", "", "图片文件 (*.png *.jpg *.jpeg *.bmp *.gif)")
                if new_path:
                    # 导入新图片
                    imported_path = self.import_image(new_path)
                    if imported_path:
                        # 删除旧图片
                        old_cover = proj.get("cover")
                        if old_cover:
                            self.delete_image(old_cover)
                        
                        # 更新项目封面
                        proj["cover"] = imported_path
                        self.save_config()
                        
                        # 重新加载图片
                        new_abs_path = os.path.join(get_base_path(), imported_path)
                        new_pixmap = QPixmap(new_abs_path)
                        if not new_pixmap.isNull():
                            scaled_new_pixmap = new_pixmap.scaled(max_width, max_height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                            image_label.setPixmap(scaled_new_pixmap)
                        
                        # 刷新列表
                        self.refresh_list()
            
            change_btn.clicked.connect(change_image)
            btn_layout.addWidget(change_btn)
        
        # 关闭按钮
        close_btn = QPushButton("关闭")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #3b82f6;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 30px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #4f96ff;
            }
        """)
        close_btn.clicked.connect(dialog.accept)
        
        btn_layout.addWidget(close_btn)
        
        layout.addWidget(image_label)
        layout.addLayout(btn_layout)
        
        dialog.exec()

    def open_item_folder(self, item):
        proj = item.data(Qt.UserRole)
        if os.path.isdir(proj["path"]):
            os.startfile(proj["path"])

    # ========== 拖拽排序保存 ==========
    def save_order_from_list(self):
        # 只在非特殊视图中保存拖拽顺序
        if self.current_cat_id in ["__all__", "__recent__"]:
            return
        
        current = [self.list.item(i).data(Qt.UserRole)["id"] for i in range(self.list.count())]
        if not current:
            return
        
        # 按当前顺序重新排列 data["projects"]
        ordered = []
        for pid in current:
            for p in self.data["projects"]:
                if p["id"] == pid:
                    ordered.append(p)
                    break
        # 保持其他未显示的项目在后面
        other = [p for p in self.data["projects"] if p["id"] not in current]
        self.data["projects"] = ordered + other
        # 保存完整的项目顺序
        self.data["project_order"] = [p["id"] for p in self.data["projects"]]
        self.save_config()

    # ========== 右键菜单 ==========
    def tree_menu(self, pos):
        item = self.tree.itemAt(pos)
        menu = QMenu()
        if item:
            cat_id = item.data(0, Qt.UserRole)
            # 编辑分类
            edit_act = menu.addAction("✏️ 编辑分类")
            # 删除分类
            del_act = menu.addAction("🗑️ 删除分类")
            action = menu.exec(self.tree.mapToGlobal(pos))
            if action == edit_act:
                self.edit_category(cat_id)
            elif action == del_act:
                self.delete_category(cat_id)
        else:
            # 空白处：新建顶级分类
            add_act = menu.addAction("➕ 新建顶级分类")
            action = menu.exec(self.tree.mapToGlobal(pos))
            if action == add_act:
                self.add_category()

    def item_menu(self, pos):
        item = self.list.itemAt(pos)
        if not item:
            return
        proj = item.data(Qt.UserRole)
        menu = QMenu()
        open_act = menu.addAction("📂 打开文件夹")
        
        # 添加软件相关菜单
        project_softwares = proj.get("softwares", [])
        if project_softwares:
            software_menu = menu.addMenu("📱 打开关联软件")
            open_all_act = software_menu.addAction("打开所有关联软件")
            open_all_act.triggered.connect(lambda: self.open_all_softwares(proj))
            
            software_menu.addSeparator()
            
            # 只显示关联软件库中的软件
            for software in self.data.get("associated_softwares", []):
                if software["id"] in project_softwares:
                    act = software_menu.addAction(software["name"])
                    act.triggered.connect(lambda checked, s=software: self.open_software(s))
        
        # 添加开发软件打开项目文件夹的选项
        project_development_softwares = proj.get("development_softwares", [])
        if project_development_softwares:
            dev_software_menu = menu.addMenu("⚙️ 用开发软件打开")
            for software in self.data.get("development_softwares", []):
                if software["id"] in project_development_softwares:
                    act = dev_software_menu.addAction(software["name"])
                    act.triggered.connect(lambda checked, s=software: self.open_software(s, proj["path"]))
        
        edit_act = menu.addAction("✏️ 编辑项目")
        move_act = menu.addAction("📁 移动到分类")
        del_act = menu.addAction("🗑️ 删除项目")
        action = menu.exec(self.list.mapToGlobal(pos))
        if action == open_act:
            self.open_item_folder(item)
        elif action == edit_act:
            self.edit_project(proj)
        elif action == move_act:
            self.move_project_category(proj)
        elif action == del_act:
            self.delete_project(proj["id"])

    # ========== 标签分配 ==========
    def assign_color_labels(self):
        """为颜色分配标签文字"""
        d = QDialog(self)
        d.setWindowTitle("标签分配")
        d.setFixedSize(420, 480)
        self.set_window_icon(d)
        d.setStyleSheet("""
            QDialog {
                background-color: #2f3542;
            }
            QLabel {
                color: #e0e0e0;
                font-size: 14px;
            }
            QLineEdit {
                background-color: #27273a;
                color: #ffffff;
                border: 1px solid #555;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 13px;
                min-height: 18px;
            }
            QLineEdit::placeholder {
                color: #888888;
            }
            QPushButton {
                background-color: #3b82f6;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 8px 20px;
                font-size: 13px;
                min-width: 80px;
                min-height: 18px;
            }
            QPushButton:hover {
                background-color: #4f96ff;
            }
        """)
        
        layout = QVBoxLayout(d)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # 标题
        title = QLabel("为颜色分配标签文字：")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: white;")
        layout.addWidget(title)
        
        # 颜色标签输入框
        color_inputs = {}
        for color_name, color_code in COLOR_LABELS.items():
            row = QHBoxLayout()
            row.setAlignment(Qt.AlignVCenter)
            row.setSpacing(10)
            
            # 左侧：颜色圆点 + 颜色名称
            left_layout = QHBoxLayout()
            left_layout.setSpacing(6)
            left_layout.setAlignment(Qt.AlignVCenter)
            
            # 颜色圆点
            dot = QLabel()
            dot.setFixedSize(14, 14)
            dot.setStyleSheet(f"background-color: {color_code}; border-radius: 7px;")
            
            # 颜色名称
            name_label = QLabel(color_name)
            name_label.setFixedWidth(50)
            name_label.setStyleSheet("color: #a0a0c0; font-size: 13px;")
            
            left_layout.addWidget(dot)
            left_layout.addWidget(name_label)
            
            # 输入框 - 显示当前设置的标签
            input_field = QLineEdit()
            input_field.setPlaceholderText("输入标签文字（可选）")
            input_field.setFixedHeight(28)
            # 获取已保存的标签
            saved_label = self.data.get("color_labels", {}).get(color_code, "")
            if saved_label:
                input_field.setText(saved_label)
            color_inputs[color_code] = input_field
            
            row.addLayout(left_layout)
            row.addWidget(input_field)
            layout.addLayout(row)
        
        layout.addStretch()
        
        # 按钮
        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("取消")
        save_btn = QPushButton("保存")
        
        def on_save():
            # 保存颜色标签映射
            self.data["color_labels"] = {}
            for color_code, input_field in color_inputs.items():
                label_text = input_field.text().strip()
                if label_text:
                    self.data["color_labels"][color_code] = label_text
            self.save_config()
            d.accept()
        
        save_btn.clicked.connect(on_save)
        cancel_btn.clicked.connect(d.reject)
        
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)
        
        d.exec()
    
    def manage_softwares(self):
        """管理软件库"""
        d = QDialog(self)
        d.setWindowTitle("软件库管理")
        d.setMinimumSize(600, 400)
        self.set_window_icon(d)
        d.setStyleSheet("""
            QDialog {
                background-color: #2f3542;
            }
            QLabel {
                color: #e0e0e0;
                font-size: 14px;
            }
            QLineEdit {
                background-color: #27273a;
                color: #ffffff;
                border: 1px solid #555;
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 13px;
                min-height: 18px;
            }
            QLineEdit::placeholder {
                color: #888888;
            }
            QPushButton {
                background-color: #3b82f6;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 13px;
                min-width: 80px;
                min-height: 18px;
            }
            QPushButton:hover {
                background-color: #4f96ff;
            }
            QListWidget {
                background-color: #1e1e2e;
                border: 1px solid #555;
                border-radius: 6px;
                color: #e0e0e0;
            }
            QListWidget::item {
                padding: 8px 12px;
                border-bottom: 1px solid #333;
            }
            QListWidget::item:hover {
                background-color: #27273a;
            }
            QListWidget::item:selected {
                background-color: #3b82f6;
                color: white;
            }
            QTabWidget {
                background-color: #27273a;
                border: 1px solid #555;
                border-radius: 6px;
            }
            QTabWidget::pane {
                border: none;
            }
            QTabBar::tab {
                background-color: #353b48;
                color: #e0e0e0;
                padding: 8px 16px;
                border: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }
            QTabBar::tab:selected {
                background-color: #27273a;
                color: white;
            }
        """)
        
        layout = QVBoxLayout(d)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # 标题
        title = QLabel("软件库管理")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: white;")
        layout.addWidget(title)
        
        # 软件库选项卡
        tab_widget = QTabWidget()
        
        # 关联软件库
        associated_tab = QWidget()
        associated_layout = QVBoxLayout(associated_tab)
        associated_list = QListWidget()
        associated_layout.addWidget(associated_list)
        tab_widget.addTab(associated_tab, "关联软件库")
        
        # 开发软件库
        development_tab = QWidget()
        development_layout = QVBoxLayout(development_tab)
        development_list = QListWidget()
        development_layout.addWidget(development_list)
        tab_widget.addTab(development_tab, "开发软件库")
        
        layout.addWidget(tab_widget)
        
        # 获取当前选中的软件库
        def get_current_software_list():
            current_index = tab_widget.currentIndex()
            if current_index == 0:  # 关联软件库
                return associated_list, "associated_softwares"
            else:  # 开发软件库
                return development_list, "development_softwares"
        
        # 刷新软件列表
        def refresh_software_list():
            # 刷新关联软件库
            associated_list.clear()
            for software in self.data.get("associated_softwares", []):
                item = QListWidgetItem()
                item.setText(f"{software['name']} - {software['path']}")
                item.setData(Qt.UserRole, software)
                associated_list.addItem(item)
            
            # 刷新开发软件库
            development_list.clear()
            for software in self.data.get("development_softwares", []):
                item = QListWidgetItem()
                item.setText(f"{software['name']} - {software['path']}")
                item.setData(Qt.UserRole, software)
                development_list.addItem(item)
        
        # 添加软件
        def add_software():
            add_dialog = QDialog(d)
            add_dialog.setWindowTitle("添加软件")
            add_dialog.setFixedSize(400, 200)
            add_dialog.setStyleSheet("""
                QDialog {
                    background-color: #2f3542;
                }
                QLabel {
                    color: #e0e0e0;
                    font-size: 14px;
                }
                QLineEdit {
                    background-color: #27273a;
                    color: #ffffff;
                    border: 1px solid #555;
                    border-radius: 6px;
                    padding: 6px 10px;
                    font-size: 13px;
                    min-height: 18px;
                }
                QPushButton {
                    background-color: #3b82f6;
                    color: #ffffff;
                    border: none;
                    border-radius: 6px;
                    padding: 8px 16px;
                    font-size: 13px;
                }
                QPushButton:hover {
                    background-color: #4f96ff;
                }
            """)
            
            add_layout = QVBoxLayout(add_dialog)
            add_layout.setContentsMargins(20, 20, 20, 20)
            add_layout.setSpacing(15)
            
            # 软件名称
            name_layout = QHBoxLayout()
            name_label = QLabel("软件名称：")
            name_label.setFixedWidth(80)
            name_input = QLineEdit()
            name_input.setPlaceholderText("输入软件名称")
            name_layout.addWidget(name_label)
            name_layout.addWidget(name_input)
            add_layout.addLayout(name_layout)
            
            # 软件路径
            path_layout = QHBoxLayout()
            path_label = QLabel("软件路径：")
            path_label.setFixedWidth(80)
            path_input = QLineEdit()
            path_input.setPlaceholderText("输入软件可执行文件路径")
            path_button = QPushButton("浏览")
            
            def browse_path():
                path, _ = QFileDialog.getOpenFileName(add_dialog, "选择软件可执行文件", "", "可执行文件 (*.exe *.bat *.cmd)")
                if path:
                    path_input.setText(path)
            
            path_button.clicked.connect(browse_path)
            path_layout.addWidget(path_label)
            path_layout.addWidget(path_input)
            path_layout.addWidget(path_button)
            add_layout.addLayout(path_layout)
            
            # 按钮
            btn_layout = QHBoxLayout()
            btn_layout.addStretch()
            cancel_btn = QPushButton("取消")
            cancel_btn.clicked.connect(add_dialog.reject)
            btn_layout.addWidget(cancel_btn)
            
            save_btn = QPushButton("保存")
            
            def save_software():
                name = name_input.text().strip()
                path = path_input.text().strip()
                if not name or not path:
                    QMessageBox.warning(add_dialog, "提示", "请填写软件名称和路径")
                    return
                
                # 检查路径是否存在
                if not os.path.exists(path):
                    QMessageBox.warning(add_dialog, "提示", "软件路径不存在")
                    return
                
                # 添加软件
                software = {
                    "id": str(uuid.uuid4()),
                    "name": name,
                    "path": path
                }
                
                # 获取当前软件库
                _, software_key = get_current_software_list()
                if software_key not in self.data:
                    self.data[software_key] = []
                self.data[software_key].append(software)
                
                self.save_config()
                refresh_software_list()
                add_dialog.accept()
            
            save_btn.clicked.connect(save_software)
            btn_layout.addWidget(save_btn)
            add_layout.addLayout(btn_layout)
            
            add_dialog.exec()
        
        # 编辑软件
        def edit_software():
            # 获取当前软件列表
            current_list, software_key = get_current_software_list()
            selected_item = current_list.currentItem()
            
            if not selected_item:
                QMessageBox.warning(d, "提示", "请选择要编辑的软件")
                return
            
            software = selected_item.data(Qt.UserRole)
            edit_dialog = QDialog(d)
            edit_dialog.setWindowTitle("编辑软件")
            edit_dialog.setFixedSize(400, 200)
            edit_dialog.setStyleSheet("""
                QDialog {
                    background-color: #2f3542;
                }
                QLabel {
                    color: #e0e0e0;
                    font-size: 14px;
                }
                QLineEdit {
                    background-color: #27273a;
                    color: #ffffff;
                    border: 1px solid #555;
                    border-radius: 6px;
                    padding: 6px 10px;
                    font-size: 13px;
                    min-height: 18px;
                }
                QPushButton {
                    background-color: #3b82f6;
                    color: #ffffff;
                    border: none;
                    border-radius: 6px;
                    padding: 8px 16px;
                    font-size: 13px;
                }
                QPushButton:hover {
                    background-color: #4f96ff;
                }
            """)
            
            edit_layout = QVBoxLayout(edit_dialog)
            edit_layout.setContentsMargins(20, 20, 20, 20)
            edit_layout.setSpacing(15)
            
            # 软件名称
            name_layout = QHBoxLayout()
            name_label = QLabel("软件名称：")
            name_label.setFixedWidth(80)
            name_input = QLineEdit(software["name"])
            name_layout.addWidget(name_label)
            name_layout.addWidget(name_input)
            edit_layout.addLayout(name_layout)
            
            # 软件路径
            path_layout = QHBoxLayout()
            path_label = QLabel("软件路径：")
            path_label.setFixedWidth(80)
            path_input = QLineEdit(software["path"])
            path_button = QPushButton("浏览")
            
            def browse_path():
                path, _ = QFileDialog.getOpenFileName(edit_dialog, "选择软件可执行文件", "", "可执行文件 (*.exe *.bat *.cmd)")
                if path:
                    path_input.setText(path)
            
            path_button.clicked.connect(browse_path)
            path_layout.addWidget(path_label)
            path_layout.addWidget(path_input)
            path_layout.addWidget(path_button)
            edit_layout.addLayout(path_layout)
            
            # 按钮
            btn_layout = QHBoxLayout()
            btn_layout.addStretch()
            cancel_btn = QPushButton("取消")
            cancel_btn.clicked.connect(edit_dialog.reject)
            btn_layout.addWidget(cancel_btn)
            
            save_btn = QPushButton("保存")
            
            def save_software():
                name = name_input.text().strip()
                path = path_input.text().strip()
                if not name or not path:
                    QMessageBox.warning(edit_dialog, "提示", "请填写软件名称和路径")
                    return
                
                # 检查路径是否存在
                if not os.path.exists(path):
                    QMessageBox.warning(edit_dialog, "提示", "软件路径不存在")
                    return
                
                # 更新软件
                for s in self.data[software_key]:
                    if s["id"] == software["id"]:
                        s["name"] = name
                        s["path"] = path
                        break
                self.save_config()
                refresh_software_list()
                edit_dialog.accept()
            
            save_btn.clicked.connect(save_software)
            btn_layout.addWidget(save_btn)
            edit_layout.addLayout(btn_layout)
            
            edit_dialog.exec()
        
        # 删除软件
        def delete_software():
            # 获取当前软件列表
            current_list, software_key = get_current_software_list()
            selected_item = current_list.currentItem()
            
            if not selected_item:
                QMessageBox.warning(d, "提示", "请选择要删除的软件")
                return
            
            software = selected_item.data(Qt.UserRole)
            reply = QMessageBox.question(d, "确认删除", f"确定要删除软件 '{software['name']}' 吗？", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if reply == QMessageBox.Yes:
                # 从软件库中删除
                self.data[software_key] = [s for s in self.data[software_key] if s["id"] != software["id"]]
                # 从所有项目的软件关联中删除
                for project in self.data.get("projects", []):
                    if "softwares" in project:
                        project["softwares"] = [sid for sid in project["softwares"] if sid != software["id"]]
                self.save_config()
                refresh_software_list()
        
        # 按钮布局
        btn_layout = QHBoxLayout()
        add_btn = QPushButton("➕ 添加软件")
        add_btn.clicked.connect(add_software)
        btn_layout.addWidget(add_btn)
        
        edit_btn = QPushButton("✏️ 编辑软件")
        edit_btn.clicked.connect(edit_software)
        btn_layout.addWidget(edit_btn)
        
        delete_btn = QPushButton("🗑️ 删除软件")
        delete_btn.clicked.connect(delete_software)
        btn_layout.addWidget(delete_btn)
        
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
        # 初始化软件列表
        refresh_software_list()
        
        d.exec()
    
    def open_software(self, software, project_path=None):
        """打开单个软件，可选传递项目路径"""
        try:
            import subprocess
            import sys
            
            if sys.platform == 'win32':
                # 在Windows上，尝试以管理员权限运行
                import ctypes
                # 检查当前是否以管理员权限运行
                is_admin = ctypes.windll.shell32.IsUserAnAdmin() != 0
                
                if not is_admin:
                    # 尝试以管理员权限运行
                    try:
                        if project_path:
                            # 带项目路径参数
                            subprocess.Popen([software["path"], project_path], shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                        else:
                            # 不带参数
                            subprocess.Popen([software["path"]], shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    except Exception:
                        # 如果失败，尝试使用runas命令
                        try:
                            if project_path:
                                # 带项目路径参数
                                cmd = f'runas /user:administrator "{software["path"]} "{project_path}""'
                            else:
                                # 不带参数
                                cmd = f'runas /user:administrator "{software["path"]}"'
                            subprocess.Popen(cmd, shell=True)
                        except Exception as e:
                            QMessageBox.warning(self, "错误", f"无法打开软件（需要管理员权限）：{str(e)}")
                            return
                else:
                    # 已经是管理员权限，直接运行
                    if project_path:
                        subprocess.Popen([software["path"], project_path])
                    else:
                        subprocess.Popen([software["path"]])
            else:
                # 非Windows平台，直接运行
                if project_path:
                    subprocess.Popen([software["path"], project_path])
                else:
                    subprocess.Popen([software["path"]])
        except Exception as e:
            QMessageBox.warning(self, "错误", f"无法打开软件：{str(e)}")

    def open_all_softwares(self, project):
        """打开项目的所有关联软件"""
        software_ids = project.get("softwares", [])
        if not software_ids:
            QMessageBox.information(self, "提示", "该项目没有关联软件")
            return
        
        opened_count = 0
        # 只从关联软件库中查找软件
        for software in self.data.get("associated_softwares", []):
            if software["id"] in software_ids:
                try:
                    import subprocess
                    subprocess.Popen([software["path"]])
                    opened_count += 1
                except Exception as e:
                    QMessageBox.warning(self, "错误", f"无法打开软件 {software['name']}：{str(e)}")
        
        if opened_count > 0:
            QMessageBox.information(self, "成功", f"已打开 {opened_count} 个软件")

    # ========== 新增分类/项目 ==========
    def add_category(self):
        name, ok = QInputDialog.getText(self,"新建分类","名称：")
        if not ok or not name.strip(): return
        # 检查 current_cat_id 是否是有效的分类 ID（不是特殊值如 "__recent__" 或 "__all__"）
        valid_cat_ids = [c["id"] for c in self.data["categories"]]
        parent = self.current_cat_id if self.current_cat_id in valid_cat_ids else None
        self.data["categories"].append({"id":str(uuid.uuid4()),"name":name.strip(),"parent":parent})
        self.save_config()
        self.refresh_tree()

    def add_project(self, cid):
        if not cid:
            QMessageBox.warning(self,"提示","请先选择左侧分类")
            return
        d = QDialog(self)
        d.setWindowTitle("添加项目")
        d.setFixedSize(480, 450)
        self.set_window_icon(d)
        form = QFormLayout(d)
        
        # 封面图片选择
        cover_layout = QHBoxLayout()
        cover_path = QLineEdit()
        cover_path.setReadOnly(True)
        cover_path.setPlaceholderText("选择封面图片（可选）")
        cover_browse = QPushButton("选择图片")
        cover_clear = QPushButton("清除")
        cover_layout.addWidget(cover_path)
        cover_layout.addWidget(cover_browse)
        cover_layout.addWidget(cover_clear)
        
        name = QLineEdit()
        path = QLineEdit()
        path.setReadOnly(True)
        browse = QPushButton("浏览")
        color = QComboBox()
        for n,c in COLOR_LABELS.items():
            # 创建圆形颜色图标
            pixmap = QPixmap(16, 16)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setBrush(QColor(c))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(0, 0, 16, 16)
            painter.end()
            # 获取设置好的标签文字
            label_text = self.data.get("color_labels", {}).get(c, n)
            color.addItem(QIcon(pixmap), label_text)
            color.setItemData(color.count()-1,c)
        remark = QTextEdit()
        remark.setPlaceholderText("备注（可选）")
        remark.setFixedHeight(70)

        form.addRow("封面图片：", cover_layout)
        form.addRow("名称：",name)
        form.addRow("路径：",path)
        form.addRow("", browse)
        form.addRow("颜色标签：",color)
        form.addRow("备注：",remark)
        
        btns = QHBoxLayout()
        cancel = QPushButton("取消")
        save = QPushButton("保存")
        btns.addWidget(cancel)
        btns.addWidget(save)
        form.addRow("", btns)

        def b():
            p = QFileDialog.getExistingDirectory()
            if p: path.setText(p)
        browse.clicked.connect(b)
        
        def cb():
            p, _ = QFileDialog.getOpenFileName(self, "选择封面图片", "", "图片文件 (*.png *.jpg *.jpeg *.bmp *.gif)")
            if p:
                # 导入图片
                imported_path = self.import_image(p)
                if imported_path:
                    cover_path.setText(imported_path)
        cover_browse.clicked.connect(cb)
        
        def cc():
            # 删除旧图片
            old_cover = cover_path.text().strip()
            if old_cover:
                self.delete_image(old_cover)
            cover_path.clear()
        cover_clear.clicked.connect(cc)

        def s():
            n = name.text().strip()
            p = path.text().strip()
            if not n or not p:
                QMessageBox.warning(self,"","名称和路径不能为空")
                return
            self.data["projects"].append({
                "id":str(uuid.uuid4()),"name":n,"path":p,"color":color.currentData(),
                "remark":remark.toPlainText().strip(),"cat_id":cid,
                "created_at": QDateTime.currentDateTime().toString(Qt.ISODate),
                "cover": cover_path.text().strip(),
                "softwares": [],
                "development_softwares": []
            })
            self.save_config()
            self.refresh_list()
            self.update_stats()
            d.accept()
        save.clicked.connect(s)
        cancel.clicked.connect(d.reject)
        d.exec()

    # ========== 编辑/删除 ==========
    def edit_category(self, cid):
        cat = next((c for c in self.data["categories"] if c["id"]==cid), None)
        if not cat: return
        name, ok = QInputDialog.getText(self, "编辑分类", "名称：", text=cat["name"])
        if ok and name.strip():
            cat["name"] = name.strip()
            self.save_config()
            self.refresh_tree()

    def delete_category(self, cid):
        # 查找子分类
        children = [c for c in self.data["categories"] if c.get("parent") == cid]
        if children:
            QMessageBox.warning(self, "提示", "请先删除该分类下的子分类")
            return
        
        # 查找该分类下的项目
        projects_in_cat = [p for p in self.data["projects"] if p["cat_id"] == cid]
        if projects_in_cat:
            reply = QMessageBox.question(self, "确认", 
                f"该分类下有 {len(projects_in_cat)} 个项目，删除分类会将这些项目设为未分类，是否继续？",
                QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.No:
                return
            # 将项目设为未分类（移到默认分类或设为None）
            default_cat = self.data["categories"][0]["id"] if self.data["categories"] else None
            for p in projects_in_cat:
                p["cat_id"] = default_cat
        
        self.data["categories"] = [c for c in self.data["categories"] if c["id"]!=cid]
        self.save_config()
        self.refresh_tree()
        if self.current_cat_id == cid:
            self.current_cat_id = None
            self.refresh_list()

    def delete_project(self, pid):
        # 查找项目并删除封面图片
        proj = next((p for p in self.data["projects"] if p["id"]==pid), None)
        if proj:
            cover = proj.get("cover")
            if cover:
                self.delete_image(cover)
        
        self.data["projects"] = [p for p in self.data["projects"] if p["id"]!=pid]
        self.save_config()
        self.refresh_list()
        self.update_stats()
    
    def move_project_category(self, proj):
        d = QDialog(self)
        d.setWindowTitle("移动项目")
        d.setFixedSize(450, 350)
        self.set_window_icon(d)
        d.setStyleSheet("""
            QDialog {
                background-color: #2f3542;
            }
            QLabel {
                color: #e0e0e0;
                font-size: 14px;
            }
            QPushButton {
                background-color: #3b82f6;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #4f96ff;
            }
            QTreeWidget {
                background-color: #1e1e2e;
                border: 1px solid #444;
                border-radius: 6px;
                color: #e0e0e0;
                font-size: 14px;
            }
            QTreeWidget::item {
                padding: 6px;
                margin: 2px;
                border-radius: 4px;
            }
            QTreeWidget::item:selected {
                background-color: #3b82f6;
            }
            QTreeWidget::item:hover {
                background-color: #353b48;
            }
        """)
        
        layout = QVBoxLayout(d)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # 提示标签
        hint_label = QLabel(f"选择要移动到的分类：")
        layout.addWidget(hint_label)
        
        # 分类树
        cat_tree = QTreeWidget()
        cat_tree.setHeaderHidden(True)
        
        # 构建分类树
        nodes = {}
        current_cat_id = proj["cat_id"]
        
        # 第一步：创建所有分类节点
        for cat in self.data["categories"]:
            item = QTreeWidgetItem([cat["name"]])
            item.setData(0, Qt.UserRole, cat["id"])
            # 使用自定义数据标记当前分类
            if cat["id"] == current_cat_id:
                item.setData(0, Qt.UserRole + 1, "current")  # 标记为当前分类
                item.setForeground(0, QColor("#57606f"))
            nodes[cat["id"]] = item
        
        # 第二步：构建树形结构
        for cat in self.data["categories"]:
            if cat["parent"] is None:
                cat_tree.addTopLevelItem(nodes[cat["id"]])
            elif cat["parent"] in nodes:
                nodes[cat["parent"]].addChild(nodes[cat["id"]])
        
        cat_tree.expandAll()
        
        # 第三步：连接选择信号，阻止选择当前分类
        def on_item_selection_changed():
            selected = cat_tree.currentItem()
            if selected and selected.data(0, Qt.UserRole + 1) == "current":
                # 如果选中了当前分类，取消选择
                cat_tree.setCurrentItem(None)
        
        cat_tree.currentItemChanged.connect(on_item_selection_changed)
        
        # 提示信息
        hint_label = QLabel(f"💡 提示：灰色分类为当前分类，无法选择（但可以移动到其子分类）")
        hint_label.setStyleSheet("""
            color: #a0a0c0;
            font-size: 12px;
            font-style: italic;
        """)
        
        # 按钮布局
        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("取消")
        confirm_btn = QPushButton("确定")
        
        def on_confirm():
            selected = cat_tree.currentItem()
            if not selected:
                QMessageBox.warning(self, "提示", "请选择一个目标分类")
                return
            
            target_cat_id = selected.data(0, Qt.UserRole)
            
            # 更新项目分类
            for p in self.data["projects"]:
                if p["id"] == proj["id"]:
                    p["cat_id"] = target_cat_id
                    break
            
            self.save_config()
            self.refresh_list()
            self.update_stats()
            d.accept()
        
        confirm_btn.clicked.connect(on_confirm)
        cancel_btn.clicked.connect(d.reject)
        
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(confirm_btn)
        
        layout.addWidget(cat_tree)
        layout.addWidget(hint_label)
        layout.addLayout(btn_layout)
        
        d.exec()
    
    def sort_projects(self, sort_type):
        """排序项目"""
        if sort_type == "name_asc":
            self.data["projects"].sort(key=lambda x: x["name"].lower())
        elif sort_type == "name_desc":
            self.data["projects"].sort(key=lambda x: x["name"].lower(), reverse=True)
        elif sort_type == "color":
            self.data["projects"].sort(key=lambda x: x["color"])
        elif sort_type == "path":
            self.data["projects"].sort(key=lambda x: x["path"].lower())
        elif sort_type == "default":
            # 恢复保存的拖拽顺序
            project_order = self.data.get("project_order", [])
            if project_order:
                # 创建项目ID到项目的映射
                project_map = {p["id"]: p for p in self.data["projects"]}
                # 按保存的顺序重新排列项目
                ordered = []
                for pid in project_order:
                    if pid in project_map:
                        ordered.append(project_map[pid])
                # 保持其他未在顺序中的项目在后面（新添加的项目）
                other = [p for p in self.data["projects"] if p["id"] not in project_order]
                self.data["projects"] = ordered + other
        
        self.save_config()
        self.refresh_list()
    
    def export_all(self):
        """导出所有数据到备份文件（包含封面图片）"""
        file_path, _ = QFileDialog.getSaveFileName(self, "导出备份", "projects_backup.zip", "ZIP文件 (*.zip)")
        if file_path:
            try:
                with zipfile.ZipFile(file_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                    # 添加数据文件
                    zipf.writestr("projects_data.json", json.dumps(self.data, ensure_ascii=False, indent=2))
                    
                    # 添加所有封面图片
                    for proj in self.data["projects"]:
                        cover_path = proj.get("cover", "")
                        if cover_path:
                            abs_cover_path = os.path.join(get_base_path(), cover_path)
                            if os.path.exists(abs_cover_path):
                                zipf.write(abs_cover_path, cover_path)
                
                QMessageBox.information(self, "成功", "数据导出成功！")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"导出失败：{str(e)}")
    
    def import_all(self):
        """从备份文件导入数据（包含封面图片）"""
        file_path, _ = QFileDialog.getOpenFileName(self, "导入备份", "", "ZIP文件 (*.zip)")
        if file_path:
            try:
                with zipfile.ZipFile(file_path, 'r') as zipf:
                    # 读取数据文件
                    with zipf.open("projects_data.json") as f:
                        imported_data = json.loads(f.read().decode('utf-8'))
                    
                    # 验证数据格式
                    if "categories" not in imported_data or "projects" not in imported_data:
                        QMessageBox.warning(self, "错误", "无效的备份文件格式！")
                        return
                    
                    # 确认是否覆盖
                    reply = QMessageBox.question(self, "确认", 
                        "导入将覆盖现有数据，是否继续？",
                        QMessageBox.Yes | QMessageBox.No)
                    if reply == QMessageBox.No:
                        return
                    
                    # 提取所有封面图片
                    for file_info in zipf.filelist:
                        if file_info.filename.startswith("res/images/"):
                            dest_path = os.path.join(get_base_path(), file_info.filename)
                            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                            with zipf.open(file_info.filename) as src, open(dest_path, 'wb') as dst:
                                dst.write(src.read())
                    
                    self.data = imported_data
                    self.save_config()
                    self.refresh_tree()
                    self.refresh_list()
                    QMessageBox.information(self, "成功", "数据导入成功！")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"导入失败：{str(e)}")
    
    def edit_project(self, proj):
        d = QDialog(self)
        d.setWindowTitle("编辑项目")
        d.setFixedSize(480, 550)  # 增加窗口高度以容纳软件关联选项
        self.set_window_icon(d)
        form = QFormLayout(d)
        
        # 封面图片选择
        cover_layout = QHBoxLayout()
        cover_path = QLineEdit(proj.get("cover", ""))
        cover_path.setReadOnly(True)
        cover_path.setPlaceholderText("选择封面图片（可选）")
        cover_browse = QPushButton("选择图片")
        cover_clear = QPushButton("清除")
        cover_layout.addWidget(cover_path)
        cover_layout.addWidget(cover_browse)
        cover_layout.addWidget(cover_clear)
        
        name = QLineEdit(proj["name"])
        path = QLineEdit(proj["path"])
        path.setReadOnly(True)
        browse = QPushButton("浏览")
        color = QComboBox()
        current_index = 0
        for n,c in COLOR_LABELS.items():
            # 创建圆形颜色图标
            pixmap = QPixmap(16, 16)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setBrush(QColor(c))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(0, 0, 16, 16)
            painter.end()
            # 获取设置好的标签文字
            label_text = self.data.get("color_labels", {}).get(c, n)
            color.addItem(QIcon(pixmap), label_text)
            color.setItemData(color.count()-1,c)
            if c == proj["color"]:
                current_index = color.count()-1
        color.setCurrentIndex(current_index)
        remark = QTextEdit(proj.get("remark",""))
        remark.setPlaceholderText("备注（可选）")
        remark.setFixedHeight(70)

        form.addRow("封面图片：", cover_layout)
        form.addRow("名称：",name)
        form.addRow("路径：",path)
        form.addRow("", browse)
        form.addRow("颜色标签：",color)
        form.addRow("备注：",remark)
        
        # 编辑创建时间
        created_at = proj.get("created_at", "")
        time_edit = QDateTimeEdit()
        time_edit.setCalendarPopup(True)
        time_edit.setStyleSheet("color:black;font-size:12px;")
        if created_at:
            try:
                from datetime import datetime
                dt = datetime.fromisoformat(created_at)
                time_edit.setDateTime(dt)
            except:
                time_edit.setDateTime(QDateTime.currentDateTime())
        else:
            time_edit.setDateTime(QDateTime.currentDateTime())
        form.addRow("创建时间：",time_edit)
        
        # 软件关联选项
        software_group = QGroupBox("关联软件")
        software_group.setStyleSheet("""
            QGroupBox {
                background-color: #27273a;
                border: 1px solid #555;
                border-radius: 6px;
                margin-top: 10px;
                padding: 10px;
                color: #e0e0e0;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #a0a0c0;
            }
        """)
        software_layout = QVBoxLayout(software_group)
        
        # 软件列表
        software_list = QListWidget()
        software_list.setFixedHeight(120)
        
        # 刷新软件列表
        def refresh_software_list():
            software_list.clear()
            project_softwares = proj.get("softwares", [])
            # 只显示关联软件库中的软件
            for software in self.data.get("associated_softwares", []):
                item = QListWidgetItem()
                item.setText(software["name"])
                item.setData(Qt.UserRole, software["id"])
                if software["id"] in project_softwares:
                    item.setCheckState(Qt.Checked)
                else:
                    item.setCheckState(Qt.Unchecked)
                software_list.addItem(item)
        
        # 连接项目点击信号
        def on_item_clicked(item):
            if item.checkState() == Qt.Checked:
                item.setCheckState(Qt.Unchecked)
            else:
                item.setCheckState(Qt.Checked)
        
        software_list.itemClicked.connect(on_item_clicked)
        software_layout.addWidget(software_list)
        
        # 管理软件按钮
        manage_software_btn = QPushButton("管理软件库")
        manage_software_btn.setStyleSheet("""
            QPushButton {
                background-color: #353b48;
                color: #e0e0e0;
                border: none;
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #454c58;
            }
        """)
        
        def manage_softwares_from_edit():
            self.manage_softwares()
            refresh_software_list()
            refresh_development_software_list()
        
        manage_software_btn.clicked.connect(manage_softwares_from_edit)
        software_layout.addWidget(manage_software_btn, alignment=Qt.AlignRight)
        
        form.addRow(software_group)
        
        # 开发软件关联选项
        development_software_group = QGroupBox("开发软件")
        development_software_group.setStyleSheet("""
            QGroupBox {
                background-color: #27273a;
                border: 1px solid #555;
                border-radius: 6px;
                margin-top: 10px;
                padding: 10px;
                color: #e0e0e0;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                color: #a0a0c0;
            }
        """)
        development_software_layout = QVBoxLayout(development_software_group)
        
        # 开发软件列表
        development_software_list = QListWidget()
        development_software_list.setFixedHeight(120)
        
        # 刷新开发软件列表
        def refresh_development_software_list():
            development_software_list.clear()
            project_development_softwares = proj.get("development_softwares", [])
            # 只显示开发软件库中的软件
            for software in self.data.get("development_softwares", []):
                item = QListWidgetItem()
                item.setText(software["name"])
                item.setData(Qt.UserRole, software["id"])
                if software["id"] in project_development_softwares:
                    item.setCheckState(Qt.Checked)
                else:
                    item.setCheckState(Qt.Unchecked)
                development_software_list.addItem(item)
        
        # 连接项目点击信号
        def on_development_item_clicked(item):
            if item.checkState() == Qt.Checked:
                item.setCheckState(Qt.Unchecked)
            else:
                item.setCheckState(Qt.Checked)
        
        development_software_list.itemClicked.connect(on_development_item_clicked)
        development_software_layout.addWidget(development_software_list)
        
        # 管理软件按钮
        manage_development_software_btn = QPushButton("管理软件库")
        manage_development_software_btn.setStyleSheet("""
            QPushButton {
                background-color: #353b48;
                color: #e0e0e0;
                border: none;
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #454c58;
            }
        """)
        
        manage_development_software_btn.clicked.connect(manage_softwares_from_edit)
        development_software_layout.addWidget(manage_development_software_btn, alignment=Qt.AlignRight)
        
        form.addRow(development_software_group)
        
        btns = QHBoxLayout()
        cancel = QPushButton("取消")
        save = QPushButton("保存")
        btns.addWidget(cancel)
        btns.addWidget(save)
        form.addRow("", btns)

        def b():
            p = QFileDialog.getExistingDirectory()
            if p: path.setText(p)
        browse.clicked.connect(b)
        
        def cb():
            p, _ = QFileDialog.getOpenFileName(self, "选择封面图片", "", "图片文件 (*.png *.jpg *.jpeg *.bmp *.gif)")
            if p:
                # 导入图片
                imported_path = self.import_image(p)
                if imported_path:
                    cover_path.setText(imported_path)
        cover_browse.clicked.connect(cb)
        
        def cc():
            # 删除旧图片
            old_cover = cover_path.text().strip()
            if old_cover:
                self.delete_image(old_cover)
            cover_path.clear()
        cover_clear.clicked.connect(cc)

        def s():
            n = name.text().strip()
            p = path.text().strip()
            if not n or not p:
                QMessageBox.warning(self,"","名称和路径不能为空")
                return
            for project in self.data["projects"]:
                if project["id"] == proj["id"]:
                    # 删除旧图片
                    old_cover = project.get("cover")
                    new_cover = cover_path.text().strip()
                    if old_cover and old_cover != new_cover:
                        self.delete_image(old_cover)
                    
                    project["name"] = n
                    project["path"] = p
                    project["color"] = color.currentData()
                    project["remark"] = remark.toPlainText().strip()
                    project["cover"] = new_cover
                    project["created_at"] = time_edit.dateTime().toString(Qt.ISODate)
                    
                    # 保存关联软件
                    project["softwares"] = []
                    for i in range(software_list.count()):
                        item = software_list.item(i)
                        if item.checkState() == Qt.Checked:
                            project["softwares"].append(item.data(Qt.UserRole))
                    
                    # 保存开发软件
                    project["development_softwares"] = []
                    for i in range(development_software_list.count()):
                        item = development_software_list.item(i)
                        if item.checkState() == Qt.Checked:
                            project["development_softwares"].append(item.data(Qt.UserRole))
                    break
            self.save_config()
            self.refresh_list()
            self.update_stats()
            d.accept()
        save.clicked.connect(s)
        cancel.clicked.connect(d.reject)
        
        # 初始化软件列表
        refresh_software_list()
        refresh_development_software_list()
        
        d.exec()

# ========== 启动 ==========
if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = ProjectManager()
    win.show()
    sys.exit(app.exec())
