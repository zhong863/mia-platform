import React, { useContext, useState } from 'react'
import { Typography, Card, Upload, Button, Space, Alert, message } from 'antd'
import { InboxOutlined, DatabaseOutlined, CheckCircleOutlined } from '@ant-design/icons'
import { LangContext, ThemeContext } from '../context'

const { Title, Paragraph, Text } = Typography
const { Dragger } = Upload

export default function UploadDatasetPanel() {
  const { lang } = useContext(LangContext)
  const { isDark } = useContext(ThemeContext)

  const [uploading, setUploading] = useState(false)
  const [done, setDone] = useState(null)

  const cardBg = isDark ? '#1d1d1f' : '#ffffff'
  const cardBorder = isDark ? '#3a3a3c' : '#e8e8e8'

  const customRequest = async ({ file, onSuccess, onError }) => {
    setUploading(true)
    setDone(null)
    const formData = new FormData()
    formData.append('file', file)
    try {
      const res = await fetch('/api/upload_dataset', { method: 'POST', body: formData })
      const data = await res.json()
      if (!res.ok) throw new Error(data.error || 'upload failed')
      setDone(data)
      message.success(lang === 'zh' ? '上传成功' : 'Upload successful')
      onSuccess(data)
    } catch (e) {
      message.error(e.message || 'upload failed')
      onError(e)
    } finally {
      setUploading(false)
    }
  }

  return (
    <div style={{ maxWidth: 800 }}>
      <Space align="center" size={12} style={{ marginBottom: 24 }}>
        <DatabaseOutlined style={{ fontSize: 28, color: '#10b981' }} />
        <Title level={3} style={{ margin: 0 }}>
          {lang === 'zh' ? '上传评测数据' : 'Upload Evaluation Data'}
        </Title>
      </Space>
      <Paragraph type="secondary" style={{ marginBottom: 24 }}>
        {lang === 'zh'
          ? '上传成员推断评测所需的分数文件（模型输出概率 + 成员/非成员标签），上传后即可在检测控制台运行评测。'
          : 'Upload the score file (model output probabilities + member/non-member labels) for evaluation. After upload, run it in the detection console.'}
      </Paragraph>

      <Card style={{ background: cardBg, borderColor: cardBorder, marginBottom: 16 }}>
        <Dragger
          name="file"
          multiple={false}
          showUploadList={false}
          customRequest={customRequest}
          disabled={uploading}
          style={{ marginBottom: 16 }}
        >
          <p className="ant-upload-drag-icon">
            <InboxOutlined style={{ color: '#10b981', fontSize: 48 }} />
          </p>
          <p className="ant-upload-text">
            {lang === 'zh' ? '点击或拖拽文件到此上传' : 'Click or drag file to upload'}
          </p>
          <p className="ant-upload-hint" style={{ fontSize: 15 }}>
            {lang === 'zh'
              ? '支持 .jsonl / .json / .npz / .npy（每行：概率 probs + 标签 label）'
              : 'Supports .jsonl / .json / .npz / .npy (per line: probs + label)'}
          </p>
        </Dragger>

        <Text type="secondary" style={{ fontSize: 15, display: 'block' }}>
          {lang === 'zh'
            ? '文件格式示例：{"pred": {"probs": [0.80, 0.07, 0.06]}, "label": 1}'
            : 'Example: {"pred": {"probs": [0.80, 0.07, 0.06]}, "label": 1}'}
        </Text>

        {done && (
          <Alert
            style={{ marginTop: 16, fontSize: 15 }}
            type="success"
            showIcon
            icon={<CheckCircleOutlined />}
            message={lang === 'zh' ? '上传成功' : 'Uploaded'}
            description={
              lang === 'zh'
                ? `已保存为「${done.name}」，现在可以去「检测控制台」选择它并运行评测。`
                : `Saved as "${done.name}". Go to the detection console and select it to run.`
            }
          />
        )}
      </Card>

      <Alert
        type="info"
        showIcon
        message={lang === 'zh' ? '说明' : 'Note'}
        description={
          lang === 'zh'
            ? '上传的文件会统一转成平台格式并保存，数据只用于学术评测。'
            : 'The file is converted to the platform format and saved, used only for academic evaluation.'
        }
      />
    </div>
  )
}
