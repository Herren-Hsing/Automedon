import shutil
import os

# 源文件路径
source_file = "/home/xhr/Attack/attack/visualwebarena/reset_shopping/reset_shopping_7770.sh"

# 读取源文件内容
with open(source_file, 'r') as f:
    content = f.read()

# 复制10份，从9986到9977
for i in range(7772, 7780, 1):
    # 新文件路径
    new_file = f"/home/xhr/Attack/attack/visualwebarena/reset_shopping/reset_shopping_{i}.sh"
    
    # 替换内容中的7770为新的数字
    new_content = content.replace('7770', str(i))
    
    # 写入新文件
    with open(new_file, 'w') as f:
        f.write(new_content)
    
    print(f"已创建: {new_file}")

print("所有文件创建完成！")
