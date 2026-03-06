import { Alert, Button, Modal, Typography } from "antd";
import { ExclamationCircleOutlined } from "@ant-design/icons";

interface DeleteConfirmModalProps {
  open: boolean;
  title: string;
  description: string;
  loading?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}

export default function DeleteConfirmModal(props: DeleteConfirmModalProps) {
  return (
    <Modal
      open={props.open}
      onCancel={props.onCancel}
      footer={null}
      centered
      width={520}
      destroyOnClose
      styles={{ body: { paddingTop: 12 } }}
      title={
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <ExclamationCircleOutlined style={{ color: "#d4380d" }} />
          <span>删除确认</span>
        </div>
      }
    >
      <Typography.Title level={5} style={{ marginTop: 8 }}>
        {props.title}
      </Typography.Title>
      <Typography.Paragraph type="secondary">{props.description}</Typography.Paragraph>

      <Alert
        showIcon
        type="warning"
        message="删除后将无法直接恢复，请确认你已经完成备份。"
        style={{ borderRadius: 10, marginBottom: 20 }}
      />

      <div style={{ display: "flex", justifyContent: "flex-end", gap: 12 }}>
        <Button onClick={props.onCancel}>取消</Button>
        <Button danger type="primary" loading={props.loading} onClick={props.onConfirm}>
          确认删除
        </Button>
      </div>
    </Modal>
  );
}
