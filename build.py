import os
import sys
import shutil
import subprocess

print("🧹 [1/3] 正在清理旧的构建垃圾...")
if os.path.exists("dist"):
    shutil.rmtree("dist")
if os.path.exists("build"):
    shutil.rmtree("build")

print("📦 [2/3] 正在使用项目图纸 (.spec) 深度编译并打包...")
python_exe = sys.executable

# 直接使用我们维护好的 .spec 文件，PyInstaller 会自动把所有 Python 代码编译进去
build_command = [
    python_exe, "-m", "PyInstaller",
    "--clean",
    "冒险王管家.spec"
]
result = subprocess.run(build_command)
if result.returncode != 0:
    print("❌ PyInstaller 打包失败！请检查上方错误信息。")
    sys.exit(1)

print("📄 [3/3] 打包完成！正在搬运说明文档...")
target_dir = "dist/冒险王管家/"

# 只需搬运文档给用户看，坚决不搬运 .py 源码文件！
for doc in ["README.md", "readme.md", "用户手册.md"]:
    if os.path.exists(doc):
        shutil.copy(doc, target_dir)
        print(f"  └─ 已搬运 {doc}")

print("\n🎉 大功告成！全新架构的 v2.2 发布包已生成！")
print("💡 提示：发给朋友时，直接把 dist 里面的【冒险王管家】整个文件夹压缩发给他们即可。")