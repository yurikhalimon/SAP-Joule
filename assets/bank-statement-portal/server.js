const express = require('express');
const multer = require('multer');
const path = require('path');
const fs = require('fs');
const { v4: uuidv4 } = require('uuid');

const app = express();
const PORT = process.env.PORT || 3000;

// Agent URL is injected at runtime via environment variable (from BTP binding)
const AGENT_URL = process.env.BANK_STATEMENT_AGENT_URL || 'http://localhost:5000';

// Upload config — keep files in memory (max 20 MB)
const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: 20 * 1024 * 1024 },
  fileFilter: (req, file, cb) => {
    const allowed = [
      'text/csv', 'application/xml', 'text/xml',
      'application/vnd.ms-excel',
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      'application/pdf', 'application/octet-stream',
      'text/plain', 'application/json'
    ];
    // Also allow by extension for formats like .dbf, .mt940 that have no standard MIME
    const ext = path.extname(file.originalname).toLowerCase();
    const allowedExts = ['.csv', '.xml', '.xls', '.xlsx', '.pdf', '.dbf', '.mt940', '.sta', '.txt'];
    if (allowed.includes(file.mimetype) || allowedExts.includes(ext)) {
      cb(null, true);
    } else {
      cb(new Error(`Unsupported file type: ${file.mimetype} (${ext})`));
    }
  }
});

// Serve static UI
app.use(express.static(path.join(__dirname, 'ui', 'dist')));
app.use(express.json());

// Health check
app.get('/health', (req, res) => res.json({ status: 'ok' }));

// Upload & process endpoint
app.post('/api/process', upload.single('file'), async (req, res) => {
  if (!req.file) {
    return res.status(400).json({ error: 'No file uploaded' });
  }

  const sessionId = uuidv4();
  const userMessage = req.body.message || `Process this bank statement file: ${req.file.originalname}`;

  try {
    // Build A2A message with file part + text part
    const a2aPayload = {
      jsonrpc: '2.0',
      id: sessionId,
      method: 'message/send',
      params: {
        message: {
          role: 'user',
          parts: [
            {
              kind: 'text',
              text: userMessage
            },
            {
              kind: 'file',
              file: {
                name: req.file.originalname,
                mimeType: req.file.mimetype || 'application/octet-stream',
                bytes: req.file.buffer.toString('base64')
              }
            }
          ]
        },
        metadata: { sessionId }
      }
    };

    const { default: fetch } = await import('node-fetch');
    const agentResponse = await fetch(AGENT_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(a2aPayload),
      timeout: 120000
    });

    if (!agentResponse.ok) {
      const errText = await agentResponse.text();
      return res.status(502).json({ error: `Agent error: ${agentResponse.status}`, detail: errText });
    }

    const agentData = await agentResponse.json();

    // Extract text response and any file artifacts from the A2A response
    const result = extractA2AResult(agentData);
    return res.json({ sessionId, ...result });

  } catch (err) {
    console.error('Processing error:', err);
    return res.status(500).json({ error: err.message });
  }
});

// Download MT940 artifact endpoint
app.get('/api/download/:sessionId', (req, res) => {
  const filePath = path.join('/tmp', `${req.params.sessionId}.mt940`);
  if (fs.existsSync(filePath)) {
    res.download(filePath, 'statement.mt940');
  } else {
    res.status(404).json({ error: 'File not found or expired' });
  }
});

// Parse A2A response into { text, mt940Content, hasFile }
function extractA2AResult(agentData) {
  try {
    const parts = agentData?.result?.status?.message?.parts || [];
    let text = '';
    let mt940Content = null;

    for (const part of parts) {
      if (part.kind === 'text') {
        text += part.text;
      } else if (part.kind === 'file' && part.file) {
        const name = (part.file.name || '').toLowerCase();
        if (name.endsWith('.mt940') || name.endsWith('.sta') || part.file.mimeType === 'text/plain') {
          mt940Content = part.file.bytes
            ? Buffer.from(part.file.bytes, 'base64').toString('utf-8')
            : part.file.uri;
        }
      }
    }

    // Fallback: scan text for MT940 markers
    if (!mt940Content && text.includes(':20:')) {
      const mt940Match = text.match(/(:20:[\s\S]+)/);
      if (mt940Match) {
        mt940Content = mt940Match[1].trim();
        text = text.replace(mt940Match[1], '').trim();
      }
    }

    return { text, mt940Content, hasFile: !!mt940Content };
  } catch {
    return { text: JSON.stringify(agentData), mt940Content: null, hasFile: false };
  }
}

// Fallback: serve React app for all non-API routes
app.get('*', (req, res) => {
  res.sendFile(path.join(__dirname, 'ui', 'dist', 'index.html'));
});

app.listen(PORT, () => {
  console.log(`Bank Statement Portal running on port ${PORT}`);
  console.log(`Agent URL: ${AGENT_URL}`);
});
