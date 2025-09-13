import PyInstaller.__main__
import shutil
import os
import sys

def build_app():
    # 清理旧构建
    build_dir = os.path.join(os.getcwd(), 'build')
    dist_dir = os.path.join(os.getcwd(), 'dist')
    
    if os.path.exists(build_dir):
        shutil.rmtree(build_dir)
    if os.path.exists(dist_dir):
        shutil.rmtree(dist_dir)
    
    # 准备资源文件
    assets = [
        ('../ffmpeg', 'ffmpeg')
    ]
    
    # 图标路径（如果有）
    icon_path = '../icons/app_icon.ico' if os.path.exists('../icons/app_icon.ico') else None
    
    # 构建命令
    cmd = [
        'main.py',
        '--name=BiliVideoProcessor',
        '--onefile',
        '--windowed',
        '--add-data=../ffmpeg;ffmpeg',
        '--distpath=../dist',
        '--workpath=../build',
        '--specpath=../build',
    ]
    
    if icon_path:
        cmd.append(f'--icon={icon_path}')
    
    # 添加资源文件
    for src, dest in assets:
        cmd.append(f'--add-data={src}{os.pathsep}{dest}')
    
    # 执行打包
    PyInstaller.__main__.run(cmd)
    
    print("\n构建完成! 可执行文件在 ../dist 目录")

if __name__ == '__main__':
    build_app()
