import React, { useState, useRef } from 'react';
import {
  FlexBox,
  Title,
  Button,
  FileUploader,
  MessageStrip,
  BusyIndicator,
  Card,
  CardHeader,
  Text,
  Label,
  TextArea
} from '@ui5/webcomponents-react';
import '@ui5/webcomponents-react/dist/Assets.js';

const ACCEPTED_EXTENSIONS = '.csv,.xml,.xls,.xlsx,.pdf,.dbf,.mt940,.sta,.txt';

export default function App() {
  const [file, setFile] = useState(null);
  const [status, setStatus] = useState('idle'); // idle | uploading | success | error
  const [message, setMessage] = useState('');
  const [mt940Content, setMt940Content] = useState('');
  const [errorText, setErrorText] = useState('');
  const fileUploaderRef = useRef(null);

  const handleFileChange = (e) => {
    const selected = e.detail?.files?.[0] || e.target?.files?.[0];
    if (selected) {
      setFile(selected);
      setStatus('idle');
      setMt940Content('');
      setMessage('');
      setErrorText('');
    }
  };

  const handleProcess = async () => {
    if (!file) return;

    setStatus('uploading');
    setMt940Content('');
    setMessage('');
    setErrorText('');

    const formData = new FormData();
    formData.append('file', file);
    formData.append('message', `Process this bank statement file: ${file.name}. Extract all transactions, apply confidence scoring, and generate a standards-compliant MT940 output.`);

    try {
      const res = await fetch('/api/process', {
        method: 'POST',
        body: formData
      });

      const data = await res.json();

      if (!res.ok) {
        setStatus('error');
        setErrorText(data.error || 'Unknown error occurred');
        return;
      }

      setStatus('success');
      setMessage(data.text || 'Processing complete.');
      if (data.mt940Content) {
        setMt940Content(data.mt940Content);
      }
    } catch (err) {
      setStatus('error');
      setErrorText(err.message);
    }
  };

  const handleDownload = () => {
    if (!mt940Content) return;
    const blob = new Blob([mt940Content], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = file ? `${file.name.split('.')[0]}.mt940` : 'statement.mt940';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleReset = () => {
    setFile(null);
    setStatus('idle');
    setMt940Content('');
    setMessage('');
    setErrorText('');
  };

  return (
    <FlexBox
      direction="Column"
      alignItems="Center"
      style={{ minHeight: '100vh', background: '#f5f6fa', padding: '2rem' }}
    >
      {/* Header */}
      <FlexBox
        direction="Column"
        alignItems="Center"
        style={{ marginBottom: '2rem', textAlign: 'center' }}
      >
        <Title level="H1" style={{ color: '#0a6ed1', marginBottom: '0.5rem' }}>
          🏦 Bank Statement Processor
        </Title>
        <Text style={{ color: '#6b6b6b', fontSize: '1rem' }}>
          Upload a bank statement in any format — CSV, XML, XLS, PDF, DBF, or MT940.
          The AI agent will parse it and generate a standards-compliant MT940 file
          ready for import into SAP F1564.
        </Text>
      </FlexBox>

      {/* Upload Card */}
      <Card
        header={<CardHeader titleText="Step 1 — Select your bank statement file" />}
        style={{ width: '100%', maxWidth: '700px', marginBottom: '1.5rem' }}
      >
        <FlexBox direction="Column" style={{ padding: '1.5rem', gap: '1rem' }}>
          <Label>Supported formats: CSV, XML, XLS, XLSX, PDF, DBF, MT940, STA, TXT</Label>
          <FlexBox alignItems="Center" style={{ gap: '1rem', flexWrap: 'wrap' }}>
            <FileUploader
              ref={fileUploaderRef}
              accept={ACCEPTED_EXTENSIONS}
              onChange={handleFileChange}
              hideInput={false}
              style={{ flex: 1 }}
            >
              <Button icon="upload" design="Emphasized">
                Choose File
              </Button>
            </FileUploader>
            {file && (
              <MessageStrip
                design="Information"
                hideCloseButton
                style={{ flex: 2 }}
              >
                Selected: <strong>{file.name}</strong> ({(file.size / 1024).toFixed(1)} KB)
              </MessageStrip>
            )}
          </FlexBox>
        </FlexBox>
      </Card>

      {/* Process Card */}
      <Card
        header={<CardHeader titleText="Step 2 — Process with AI Agent" />}
        style={{ width: '100%', maxWidth: '700px', marginBottom: '1.5rem' }}
      >
        <FlexBox direction="Column" style={{ padding: '1.5rem', gap: '1rem' }}>
          <Text style={{ color: '#6b6b6b' }}>
            The AI agent will extract all transactions, detect Ukrainian locale formatting,
            apply confidence scoring, and convert to MT940 format.
          </Text>

          <FlexBox style={{ gap: '1rem' }}>
            <Button
              design="Emphasized"
              icon="ai"
              disabled={!file || status === 'uploading'}
              onClick={handleProcess}
            >
              {status === 'uploading' ? 'Processing…' : 'Process Statement'}
            </Button>
            {status !== 'idle' && (
              <Button design="Transparent" icon="refresh" onClick={handleReset}>
                Reset
              </Button>
            )}
          </FlexBox>

          {status === 'uploading' && (
            <FlexBox alignItems="Center" style={{ gap: '1rem' }}>
              <BusyIndicator active size="Small" />
              <Text>AI agent is parsing your bank statement…</Text>
            </FlexBox>
          )}

          {status === 'error' && (
            <MessageStrip design="Negative" hideCloseButton={false}>
              {errorText}
            </MessageStrip>
          )}

          {status === 'success' && message && (
            <MessageStrip design="Positive" hideCloseButton>
              {message}
            </MessageStrip>
          )}
        </FlexBox>
      </Card>

      {/* Result Card — shown only when MT940 is ready */}
      {mt940Content && (
        <Card
          header={<CardHeader titleText="Step 3 — Download MT940 for SAP F1564 import" />}
          style={{ width: '100%', maxWidth: '700px', marginBottom: '1.5rem' }}
        >
          <FlexBox direction="Column" style={{ padding: '1.5rem', gap: '1rem' }}>
            <MessageStrip design="Positive" hideCloseButton>
              ✅ MT940 file generated successfully. Download and import into{' '}
              <strong>SAP F1564 Manage Bank Statements</strong>.
            </MessageStrip>

            <Button
              design="Emphasized"
              icon="download"
              onClick={handleDownload}
              style={{ alignSelf: 'flex-start' }}
            >
              Download MT940 File
            </Button>

            <Label>Preview:</Label>
            <TextArea
              value={mt940Content}
              rows={10}
              readonly
              style={{ fontFamily: 'monospace', fontSize: '0.85rem', width: '100%' }}
            />
          </FlexBox>
        </Card>
      )}

      {/* Footer */}
      <Text style={{ color: '#aaa', fontSize: '0.8rem', marginTop: '2rem' }}>
        Bank Statement Processor · Powered by SAP AI Core
      </Text>
    </FlexBox>
  );
}
