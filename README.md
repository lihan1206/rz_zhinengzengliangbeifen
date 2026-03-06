# 智能增量备份软件

## 🛠 技术栈
- Frontend: React 18 + TypeScript + Ant Design + Vite
- Backend: FastAPI + SQLAlchemy + APScheduler + JWT
- Database: MySQL 8.0

## 🚀 启动指南 (How to Run)
1. 确保 Docker Desktop 已启动。
2. 在根目录执行：`docker compose up --build`
3. 等待容器启动完成。

## 🔗 服务地址 (Services)
- Frontend: http://localhost:3207
- Backend Swagger: http://localhost:8207/docs
- Database: localhost:3307 (user: root / pass: root)

## 🧪 测试账号
- Admin: admin / 123456
- Operator: ops / 123456
- Viewer: viewer / 123456

## 功能说明
- 增量备份：基于时间戳识别 `managed_data` 变更，生成压缩备份文件。
- 全量备份：对业务数据全量快照并计算 SHA256 校验码。
- 自动调度：按任务间隔自动执行备份，支持自动校验。
- 数据校验：可手动执行备份文件完整性校验。
- 恢复管理：支持模拟恢复（Dry Run）与正式恢复。
- 告警与审计：失败自动告警，关键操作写入审计日志。
- 存储策略：支持备份保留天数、自动清理。

## 目录结构
- `backend/`: FastAPI 后端
- `frontend/`: React 管理端
- `docker-compose.yml`: 全链路容器编排
