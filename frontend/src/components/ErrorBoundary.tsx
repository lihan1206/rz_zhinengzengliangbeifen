import React from "react";
import { Button, Result } from "antd";

interface Props {
  children: React.ReactNode;
}

interface State {
  hasError: boolean;
}

export default class ErrorBoundary extends React.Component<Props, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(): State {
    return { hasError: true };
  }

  componentDidCatch(): void {
    // 这里保留扩展位，后续可接入 Sentry/日志平台。
  }

  render() {
    if (this.state.hasError) {
      return (
        <Result
          status="error"
          title="页面出现异常"
          subTitle="系统已拦截本次渲染错误，请刷新页面后重试。"
          extra={
            <Button type="primary" onClick={() => window.location.reload()}>
              立即刷新
            </Button>
          }
        />
      );
    }
    return this.props.children;
  }
}
