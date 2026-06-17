# 犬博士 - HuggingFace Spaces 部署指南

## 前置准备

### 1. 注册 HuggingFace 账号
打开 https://huggingface.co/join ，用邮箱注册（免费）

### 2. 安装 Git LFS（用于上传 96MB 模型文件）
```bash
# Windows: 下载安装 https://git-lfs.com/
# 或命令行:
git lfs install
```

---

## 部署步骤（5步）

### 第1步：创建 Space

1. 登录后访问 https://huggingface.co/new-space
2. 填写：
   - **Space Name**: `dog-doctor`（或你喜欢的名字）
   - **License**: MIT
   - **Space SDK**: 选 **Docker**（最下面）
   - **Docker Template**: 选 **Blank**
3. 点击 **Create Space**

### 第2步：克隆 Space 仓库

```bash
# 复制你 Space 页面的克隆地址，类似：
git clone https://huggingface.co/spaces/你的用户名/dog-doctor
cd dog-doctor
```

### 第3步：复制项目文件到 Space 目录

将本项目的以下文件复制到克隆的 Space 目录：
```
Dockerfile
.dockerignore
requirements_cloud.txt
backend/        （整个目录）
web/            （整个目录）
```

> ⚠️ 不要复制 `.git` 目录、`start.bat`、测试文件等

### 第4步：提交并推送

```bash
git add .
git commit -m "Deploy dog-doctor to HuggingFace Spaces"
git push
```

### 第5步：等待构建

推送后 HuggingFace 会自动开始构建 Docker 镜像（约 5-10 分钟）。
构建完成后，访问你的 Space URL 即可：

```
https://huggingface.co/spaces/你的用户名/dog-doctor
```

也可以直接用短链接：
```
https://你的用户名-dog-doctor.hf.space
```

---

## 验证

部署成功后：
- 打开网址 → 看到犬博士主页 ✅
- 点击"品种百科" → 120种犬种数据正常展示 ✅
- 上传狗狗照片 → AI识别返回结果 ✅

---

## 注意事项

| 项目 | 说明 |
|------|------|
| 免费额度 | CPU 2核 / 16GB 内存，足够推理使用 |
| 推理速度 | CPU 推理约 2-5 秒/张（比 GPU 慢但可用） |
| 模型大小 | 96MB，通过 Git LFS 自动处理 |
| 休眠策略 | 免费版不活跃时会休眠，有请求时自动唤醒 |

---

## 常见问题

**Q: 构建失败怎么办？**
查看 Space 页面的 "Build Logs" 查看错误详情。

**Q: 如何更新代码？**
本地修改后 `git push` 即可，自动重新构建。

**Q: 模型文件太大 push 失败？**
确认已安装 Git LFS：`git lfs install && git lfs track "*.pth"`
