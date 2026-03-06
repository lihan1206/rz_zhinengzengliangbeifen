import { useEffect, useMemo, useState } from "react";
import {
  Alert,
  App as AntdApp,
  Badge,
  Button,
  Card,
  Col,
  Form,
  Input,
  InputNumber,
  Layout,
  Menu,
  Modal,
  Row,
  Segmented,
  Skeleton,
  Space,
  Spin,
  Statistic,
  Switch,
  Table,
  Tabs,
  Tag,
  Typography
} from "antd";
import {
  AlertOutlined,
  DatabaseOutlined,
  FileSyncOutlined,
  LockOutlined,
  LogoutOutlined,
  PieChartOutlined,
  ScheduleOutlined,
  UserOutlined
} from "@ant-design/icons";
import dayjs from "dayjs";
import { z } from "zod";

import api, { getErrorMessage } from "./api/client";
import DeleteConfirmModal from "./components/DeleteConfirmModal";
import type {
  AlertEvent,
  AuditLog,
  BackupRecord,
  BackupTask,
  DashboardSummary,
  ManagedData,
  StorageConfig,
  UserInfo
} from "./types";

const { Header, Sider, Content } = Layout;

type MenuKey = "dashboard" | "data" | "tasks" | "backups" | "ops";

const taskSchema = z.object({
  name: z.string().min(2, "任务名至少 2 个字符"),
  backup_type: z.enum(["full", "incremental"]),
  strategy: z.string().min(3, "策略不能为空"),
  interval_minutes: z.number().int().min(5, "最小 5 分钟").max(1440, "最大 1440 分钟"),
  priority: z.number().int().min(1).max(10),
  auto_verify: z.boolean(),
  enabled: z.boolean()
});

const dataSchema = z.object({
  name: z.string().min(2, "名称至少 2 个字符"),
  value: z.string().min(1, "内容不能为空")
});

const storageSchema = z.object({
  retention_days: z.number().int().min(1, "至少保留 1 天").max(365, "最多 365 天"),
  compression_enabled: z.boolean(),
  encryption_enabled: z.boolean()
});

export default function App() {
  const { message } = AntdApp.useApp();
  const [token, setToken] = useState<string | null>(localStorage.getItem("backup_token"));
  const [user, setUser] = useState<UserInfo | null>(null);
  const [activeMenu, setActiveMenu] = useState<MenuKey>("dashboard");

  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [tasks, setTasks] = useState<BackupTask[]>([]);
  const [records, setRecords] = useState<BackupRecord[]>([]);
  const [dataRows, setDataRows] = useState<ManagedData[]>([]);
  const [alerts, setAlerts] = useState<AlertEvent[]>([]);
  const [audits, setAudits] = useState<AuditLog[]>([]);
  const [storageConfig, setStorageConfig] = useState<StorageConfig | null>(null);

  const [loading, setLoading] = useState(false);
  const [taskModalOpen, setTaskModalOpen] = useState(false);
  const [editingTask, setEditingTask] = useState<BackupTask | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<{ type: "task" | "data"; id: number; name: string } | null>(
    null
  );

  const [taskForm] = Form.useForm();
  const [dataForm] = Form.useForm();
  const [storageForm] = Form.useForm();

  const menuItems = useMemo(
    () => [
      { key: "dashboard", icon: <PieChartOutlined />, label: "运行总览" },
      { key: "data", icon: <DatabaseOutlined />, label: "业务数据" },
      { key: "tasks", icon: <ScheduleOutlined />, label: "备份任务" },
      { key: "backups", icon: <FileSyncOutlined />, label: "备份与恢复" },
      { key: "ops", icon: <AlertOutlined />, label: "告警与审计" }
    ],
    []
  );

  const canWrite = user?.role === "admin" || user?.role === "operator";

  const loadAll = async () => {
    if (!token) return;
    setLoading(true);
    try {
      const [meRes, summaryRes, taskRes, backupRes, dataRes, alertRes, auditRes, storageRes] = await Promise.all([
        api.get<UserInfo>("/auth/me"),
        api.get<DashboardSummary>("/dashboard/summary"),
        api.get<BackupTask[]>("/tasks"),
        api.get<BackupRecord[]>("/backups"),
        api.get<ManagedData[]>("/data"),
        api.get<AlertEvent[]>("/alerts/events"),
        api.get<AuditLog[]>("/audit/logs"),
        api.get<StorageConfig>("/storage/config")
      ]);

      setUser(meRes.data);
      setSummary(summaryRes.data);
      setTasks(taskRes.data);
      setRecords(backupRes.data);
      setDataRows(dataRes.data);
      setAlerts(alertRes.data);
      setAudits(auditRes.data);
      setStorageConfig(storageRes.data);
      storageForm.setFieldsValue(storageRes.data);
    } catch (error) {
      message.error(getErrorMessage(error));
      if (getErrorMessage(error).includes("登录已失效")) {
        onLogout();
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const onLogout = () => {
    localStorage.removeItem("backup_token");
    setToken(null);
    setUser(null);
  };

  const onLogin = async (values: { username: string; password: string }) => {
    try {
      const res = await api.post<{ access_token: string }>("/auth/login", values);
      localStorage.setItem("backup_token", res.data.access_token);
      setToken(res.data.access_token);
      message.success("登录成功");
    } catch (error) {
      message.error(getErrorMessage(error));
    }
  };

  const submitTask = async () => {
    try {
      const raw = await taskForm.validateFields();
      const parsed = taskSchema.safeParse(raw);
      if (!parsed.success) {
        message.error(parsed.error.issues[0]?.message ?? "任务参数不正确");
        return;
      }

      if (editingTask) {
        await api.put(`/tasks/${editingTask.id}`, parsed.data);
        message.success("任务更新成功");
      } else {
        await api.post("/tasks", parsed.data);
        message.success("任务创建成功");
      }
      setTaskModalOpen(false);
      setEditingTask(null);
      taskForm.resetFields();
      await loadAll();
    } catch (error) {
      message.error(getErrorMessage(error));
    }
  };

  const triggerBackup = async (type: "full" | "incremental") => {
    try {
      await api.post(`/backups/trigger/${type}`, { task_id: null });
      message.success(type === "full" ? "全量备份已触发" : "增量备份已触发");
      await loadAll();
    } catch (error) {
      message.error(getErrorMessage(error));
    }
  };

  const verifyBackup = async (id: number) => {
    try {
      await api.post(`/backups/${id}/verify`);
      message.success("校验已完成");
      await loadAll();
    } catch (error) {
      message.error(getErrorMessage(error));
    }
  };

  const restoreBackup = async (id: number, dryRun: boolean) => {
    try {
      await api.post(`/backups/${id}/restore`, {
        dry_run: dryRun,
        target_database: "smart_backup",
        target_table: "managed_data"
      });
      message.success(dryRun ? "模拟恢复完成" : "恢复已执行");
      await loadAll();
    } catch (error) {
      message.error(getErrorMessage(error));
    }
  };

  const mergeBackups = async () => {
    try {
      await api.post("/backups/merge");
      message.success("增量合并已完成");
      await loadAll();
    } catch (error) {
      message.error(getErrorMessage(error));
    }
  };

  const createData = async () => {
    try {
      const raw = await dataForm.validateFields();
      const parsed = dataSchema.safeParse(raw);
      if (!parsed.success) {
        message.error(parsed.error.issues[0]?.message ?? "数据不合法");
        return;
      }
      await api.post("/data", parsed.data);
      dataForm.resetFields();
      message.success("新增成功");
      await loadAll();
    } catch (error) {
      message.error(getErrorMessage(error));
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      if (deleteTarget.type === "task") {
        await api.delete(`/tasks/${deleteTarget.id}`);
      } else {
        await api.delete(`/data/${deleteTarget.id}`);
      }
      message.success("删除成功");
      setDeleteTarget(null);
      await loadAll();
    } catch (error) {
      message.error(getErrorMessage(error));
    }
  };

  const saveStorageConfig = async () => {
    try {
      const raw = await storageForm.validateFields();
      const parsed = storageSchema.safeParse(raw);
      if (!parsed.success) {
        message.error(parsed.error.issues[0]?.message ?? "存储配置无效");
        return;
      }
      await api.put("/storage/config", parsed.data);
      message.success("存储策略更新成功");
      await loadAll();
    } catch (error) {
      message.error(getErrorMessage(error));
    }
  };

  const cleanupStorage = async () => {
    try {
      await api.post("/storage/cleanup");
      message.success("过期备份清理完成");
      await loadAll();
    } catch (error) {
      message.error(getErrorMessage(error));
    }
  };

  const renderDashboard = () => (
    <div>
      {!summary ? (
        <Skeleton active paragraph={{ rows: 8 }} />
      ) : (
        <Row gutter={[16, 16]}>
          <Col xs={24} md={8}>
            <Card className="metric-card">
              <Statistic title="备份任务总数" value={summary.total_tasks} />
            </Card>
          </Col>
          <Col xs={24} md={8}>
            <Card className="metric-card">
              <Statistic title="已启用任务" value={summary.enabled_tasks} />
            </Card>
          </Col>
          <Col xs={24} md={8}>
            <Card className="metric-card">
              <Statistic title="业务数据行数" value={summary.data_rows} />
            </Card>
          </Col>
          <Col xs={24} md={8}>
            <Card className="metric-card success-card">
              <Statistic title="成功备份" value={summary.success_backups} />
            </Card>
          </Col>
          <Col xs={24} md={8}>
            <Card className="metric-card warning-card">
              <Statistic title="失败备份" value={summary.failed_backups} />
            </Card>
          </Col>
          <Col xs={24} md={8}>
            <Card className="metric-card">
              <Statistic title="备份记录总数" value={summary.total_backups} />
            </Card>
          </Col>
        </Row>
      )}

      <Card style={{ marginTop: 16 }}>
        <Space wrap>
          <Button type="primary" onClick={() => void triggerBackup("full")} disabled={!canWrite}>
            手动触发全量备份
          </Button>
          <Button onClick={() => void triggerBackup("incremental")} disabled={!canWrite}>
            手动触发增量备份
          </Button>
          <Button onClick={() => void mergeBackups()} disabled={!canWrite}>
            执行增量合并
          </Button>
        </Space>
        <Alert
          style={{ marginTop: 12 }}
          type="info"
          showIcon
          message="当前系统支持按时间戳增量识别，并可合并最近多条增量备份。"
        />
      </Card>
    </div>
  );

  const renderData = () => (
    <Row gutter={[16, 16]}>
      <Col xs={24} lg={8}>
        <Card title="新增业务数据" className="panel-card">
          <Form form={dataForm} layout="vertical">
            <Form.Item label="数据名称" name="name" rules={[{ required: true, message: "请输入名称" }]}>
              <Input placeholder="例如：订单服务" />
            </Form.Item>
            <Form.Item label="数据内容" name="value" rules={[{ required: true, message: "请输入内容" }]}>
              <Input.TextArea rows={4} placeholder="请输入业务变更描述" />
            </Form.Item>
            <Button type="primary" block onClick={() => void createData()} disabled={!canWrite}>
              提交数据
            </Button>
          </Form>
        </Card>
      </Col>
      <Col xs={24} lg={16}>
        <Card title="业务数据列表" className="panel-card">
          <Table<ManagedData>
            rowKey="id"
            dataSource={dataRows}
            pagination={{ pageSize: 6 }}
            columns={[
              { title: "ID", dataIndex: "id", width: 80 },
              { title: "名称", dataIndex: "name" },
              { title: "内容", dataIndex: "value", ellipsis: true },
              {
                title: "更新时间",
                dataIndex: "updated_at",
                render: (value: string) => dayjs(value).format("YYYY-MM-DD HH:mm:ss")
              },
              {
                title: "操作",
                render: (_, row) => (
                  <Button
                    danger
                    size="small"
                    disabled={!canWrite}
                    onClick={() => setDeleteTarget({ type: "data", id: row.id, name: row.name })}
                  >
                    删除
                  </Button>
                )
              }
            ]}
          />
        </Card>
      </Col>
    </Row>
  );

  const renderTasks = () => (
    <Card
      className="panel-card"
      title="备份任务管理"
      extra={
        <Button
          type="primary"
          disabled={!canWrite}
          onClick={() => {
            setEditingTask(null);
            taskForm.setFieldsValue({
              backup_type: "incremental",
              strategy: "timestamp",
              interval_minutes: 60,
              priority: 5,
              auto_verify: true,
              enabled: true
            });
            setTaskModalOpen(true);
          }}
        >
          新建任务
        </Button>
      }
    >
      <Table<BackupTask>
        rowKey="id"
        dataSource={tasks}
        pagination={{ pageSize: 8 }}
        columns={[
          { title: "任务名称", dataIndex: "name" },
          {
            title: "类型",
            dataIndex: "backup_type",
            render: (value: string) =>
              value === "full" ? <Tag color="blue">全量</Tag> : <Tag color="geekblue">增量</Tag>
          },
          { title: "策略", dataIndex: "strategy" },
          { title: "间隔(分钟)", dataIndex: "interval_minutes" },
          {
            title: "状态",
            dataIndex: "enabled",
            render: (value: boolean) => (value ? <Badge status="success" text="启用" /> : <Badge status="default" text="停用" />)
          },
          {
            title: "操作",
            render: (_, row) => (
              <Space>
                <Button
                  size="small"
                  disabled={!canWrite}
                  onClick={() => {
                    setEditingTask(row);
                    taskForm.setFieldsValue(row);
                    setTaskModalOpen(true);
                  }}
                >
                  编辑
                </Button>
                <Button
                  size="small"
                  danger
                  disabled={!canWrite}
                  onClick={() => setDeleteTarget({ type: "task", id: row.id, name: row.name })}
                >
                  删除
                </Button>
              </Space>
            )
          }
        ]}
      />
    </Card>
  );

  const renderBackups = () => (
    <Card className="panel-card" title="备份记录与恢复">
      <Table<BackupRecord>
        rowKey="id"
        dataSource={records}
        pagination={{ pageSize: 8 }}
        scroll={{ x: 1080 }}
        columns={[
          { title: "记录ID", dataIndex: "id", width: 90 },
          {
            title: "类型",
            dataIndex: "backup_type",
            render: (value: string) => (value === "full" ? "全量" : "增量")
          },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => {
              if (value === "success") return <Tag color="success">成功</Tag>;
              if (value === "running") return <Tag color="processing">执行中</Tag>;
              return <Tag color="error">失败</Tag>;
            }
          },
          {
            title: "校验",
            dataIndex: "verify_status",
            render: (value: string) => {
              if (value === "success") return <Tag color="success">通过</Tag>;
              if (value === "failed") return <Tag color="error">失败</Tag>;
              return <Tag>待校验</Tag>;
            }
          },
          { title: "数据行数", dataIndex: "row_count" },
          {
            title: "开始时间",
            dataIndex: "started_at",
            render: (value: string) => dayjs(value).format("YYYY-MM-DD HH:mm:ss")
          },
          {
            title: "操作",
            fixed: "right",
            width: 270,
            render: (_, row) => (
              <Space wrap>
                <Button size="small" onClick={() => void verifyBackup(row.id)} disabled={!canWrite || row.status !== "success"}>
                  立即校验
                </Button>
                <Button size="small" onClick={() => void restoreBackup(row.id, true)} disabled={!canWrite || row.status !== "success"}>
                  模拟恢复
                </Button>
                <Button
                  size="small"
                  type="primary"
                  ghost
                  onClick={() => {
                    Modal.confirm({
                      title: "执行真实恢复",
                      content: "将把备份内容写回业务数据表，建议先做模拟恢复。是否继续？",
                      okText: "确认执行",
                      cancelText: "取消",
                      onOk: () => restoreBackup(row.id, false)
                    });
                  }}
                  disabled={!canWrite || row.status !== "success"}
                >
                  正式恢复
                </Button>
              </Space>
            )
          }
        ]}
      />
    </Card>
  );

  const renderOps = () => (
    <Tabs
      items={[
        {
          key: "storage",
          label: "存储策略",
          children: (
            <Card className="panel-card">
              <Form form={storageForm} layout="vertical">
                <Row gutter={16}>
                  <Col xs={24} md={8}>
                    <Form.Item
                      label="备份保留天数"
                      name="retention_days"
                      rules={[{ required: true, message: "请输入保留天数" }]}
                    >
                      <InputNumber min={1} max={365} style={{ width: "100%" }} />
                    </Form.Item>
                  </Col>
                  <Col xs={24} md={8}>
                    <Form.Item label="启用压缩" name="compression_enabled" valuePropName="checked">
                      <Switch checkedChildren="开启" unCheckedChildren="关闭" />
                    </Form.Item>
                  </Col>
                  <Col xs={24} md={8}>
                    <Form.Item label="启用加密" name="encryption_enabled" valuePropName="checked">
                      <Switch checkedChildren="开启" unCheckedChildren="关闭" />
                    </Form.Item>
                  </Col>
                </Row>
                <Space>
                  <Button type="primary" onClick={() => void saveStorageConfig()} disabled={!canWrite}>
                    保存策略
                  </Button>
                  <Button danger onClick={() => void cleanupStorage()} disabled={!canWrite}>
                    清理过期备份
                  </Button>
                </Space>
                {storageConfig ? (
                  <Alert
                    style={{ marginTop: 16 }}
                    type="info"
                    showIcon
                    message={`存储路径：${storageConfig.local_path}（${storageConfig.provider}）`}
                  />
                ) : null}
              </Form>
            </Card>
          )
        },
        {
          key: "alerts",
          label: "告警历史",
          children: (
            <Card className="panel-card">
              <Table<AlertEvent>
                rowKey="id"
                dataSource={alerts}
                pagination={{ pageSize: 8 }}
                columns={[
                  { title: "ID", dataIndex: "id", width: 80 },
                  {
                    title: "级别",
                    dataIndex: "level",
                    render: (value: string) =>
                      value === "error" ? <Tag color="error">错误</Tag> : <Tag color="processing">信息</Tag>
                  },
                  { title: "内容", dataIndex: "message" },
                  {
                    title: "是否已处理",
                    dataIndex: "resolved",
                    render: (value: boolean) => (value ? "是" : "否")
                  },
                  {
                    title: "时间",
                    dataIndex: "created_at",
                    render: (value: string) => dayjs(value).format("YYYY-MM-DD HH:mm:ss")
                  }
                ]}
              />
            </Card>
          )
        },
        {
          key: "audit",
          label: "审计日志",
          children: (
            <Card className="panel-card">
              <Table<AuditLog>
                rowKey="id"
                dataSource={audits}
                pagination={{ pageSize: 8 }}
                scroll={{ x: 960 }}
                columns={[
                  { title: "ID", dataIndex: "id", width: 80 },
                  { title: "操作人", dataIndex: "actor", width: 120 },
                  { title: "动作", dataIndex: "action", width: 140 },
                  { title: "目标类型", dataIndex: "target_type", width: 140 },
                  { title: "目标ID", dataIndex: "target_id", width: 120 },
                  { title: "详情", dataIndex: "detail" },
                  {
                    title: "时间",
                    dataIndex: "created_at",
                    width: 190,
                    render: (value: string) => dayjs(value).format("YYYY-MM-DD HH:mm:ss")
                  }
                ]}
              />
            </Card>
          )
        }
      ]}
    />
  );

  if (!token) {
    return (
      <div className="login-wrapper">
        <Card className="login-card">
          <Typography.Title level={3} style={{ marginBottom: 4 }}>
            智能增量备份平台
          </Typography.Title>
          <Typography.Paragraph type="secondary" style={{ marginBottom: 20 }}>
            面向 MySQL 的自动备份、恢复与审计系统
          </Typography.Paragraph>
          <Form layout="vertical" onFinish={(values) => void onLogin(values)}>
            <Form.Item label="用户名" name="username" rules={[{ required: true, message: "请输入用户名" }]}>
              <Input prefix={<UserOutlined />} placeholder="请输入账号" />
            </Form.Item>
            <Form.Item label="密码" name="password" rules={[{ required: true, message: "请输入密码" }]}>
              <Input.Password prefix={<LockOutlined />} placeholder="请输入密码" />
            </Form.Item>
            <Button htmlType="submit" type="primary" block>
              登录系统
            </Button>
          </Form>
          <Typography.Paragraph type="secondary" style={{ marginTop: 12, marginBottom: 0 }}>
            测试账号：admin / 123456
          </Typography.Paragraph>
        </Card>
      </div>
    );
  }

  return (
    <Layout className="app-shell">
      <Sider width={240} breakpoint="lg" collapsedWidth={0} className="app-sider">
        <div className="brand">智能增量备份</div>
        <Menu
          theme="dark"
          selectedKeys={[activeMenu]}
          items={menuItems}
          onClick={(event) => setActiveMenu(event.key as MenuKey)}
        />
      </Sider>
      <Layout>
        <Header className="app-header">
          <Space>
            <Segmented
              options={[
                { label: "总览", value: "dashboard" },
                { label: "业务数据", value: "data" },
                { label: "任务", value: "tasks" },
                { label: "备份", value: "backups" },
                { label: "运维", value: "ops" }
              ]}
              value={activeMenu}
              onChange={(value) => setActiveMenu(value as MenuKey)}
            />
          </Space>
          <Space>
            <Tag color="gold">{user?.role === "admin" ? "管理员" : user?.role === "operator" ? "运维" : "只读"}</Tag>
            <Typography.Text>{user?.username}</Typography.Text>
            <Button icon={<LogoutOutlined />} onClick={onLogout}>
              退出
            </Button>
          </Space>
        </Header>

        <Content className="app-content">
          <Spin spinning={loading} tip="加载中...">
            {activeMenu === "dashboard" && renderDashboard()}
            {activeMenu === "data" && renderData()}
            {activeMenu === "tasks" && renderTasks()}
            {activeMenu === "backups" && renderBackups()}
            {activeMenu === "ops" && renderOps()}
          </Spin>
        </Content>
      </Layout>

      <Modal
        open={taskModalOpen}
        onCancel={() => {
          setTaskModalOpen(false);
          setEditingTask(null);
        }}
        onOk={() => void submitTask()}
        okText={editingTask ? "保存修改" : "创建任务"}
        cancelText="取消"
        title={editingTask ? "编辑备份任务" : "新建备份任务"}
      >
        <Form form={taskForm} layout="vertical" initialValues={{ backup_type: "incremental", strategy: "timestamp" }}>
          <Form.Item label="任务名称" name="name" rules={[{ required: true, message: "请输入任务名称" }]}>
            <Input />
          </Form.Item>
          <Form.Item label="备份类型" name="backup_type" rules={[{ required: true }]}>
            <Segmented
              block
              options={[
                { label: "全量", value: "full" },
                { label: "增量", value: "incremental" }
              ]}
            />
          </Form.Item>
          <Form.Item label="策略" name="strategy" rules={[{ required: true, message: "请输入策略" }]}>
            <Input placeholder="例如：timestamp / full" />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item label="调度间隔(分钟)" name="interval_minutes" rules={[{ required: true }]}>
                <InputNumber min={5} max={1440} style={{ width: "100%" }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="优先级(1-10)" name="priority" rules={[{ required: true }]}>
                <InputNumber min={1} max={10} style={{ width: "100%" }} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item label="自动校验" name="auto_verify" valuePropName="checked">
                <Switch checkedChildren="开启" unCheckedChildren="关闭" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="任务启用" name="enabled" valuePropName="checked">
                <Switch checkedChildren="启用" unCheckedChildren="停用" />
              </Form.Item>
            </Col>
          </Row>
        </Form>
      </Modal>

      <DeleteConfirmModal
        open={!!deleteTarget}
        title={deleteTarget ? `你将删除「${deleteTarget.name}」` : "删除"}
        description="请确认本次删除操作。系统会记录审计日志。"
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void confirmDelete()}
      />
    </Layout>
  );
}
