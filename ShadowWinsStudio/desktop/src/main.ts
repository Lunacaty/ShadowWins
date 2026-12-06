import { app, BrowserWindow, ipcMain, shell } from 'electron';
import { spawn, type ChildProcess } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import {
  syncSvwbCardsViaBrowser,
  syncSvwbCrViaBrowser,
  syncSvwbTierViaBrowser,
} from './svwbBridge';

const BACKEND_PORT = Number(process.env.SHADOWWINS_PORT || 8765);
const DEV_FRONTEND_URL = process.env.SHADOWWINS_DEV_URL || 'http://127.0.0.1:5173';
let backendProc: ChildProcess | null = null;
let mainWindow: BrowserWindow | null = null;

function isBackendReady(): Promise<boolean> {
  return new Promise((resolve) => {
    const req = http.get(`http://127.0.0.1:${BACKEND_PORT}/api/health`, (res) => {
      resolve(res.statusCode === 200);
      res.resume();
    });
    req.on('error', () => resolve(false));
    req.setTimeout(800, () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function ensureBackendRunning(): Promise<void> {
  if (await isBackendReady()) return;

  const backendDir = app.isPackaged
    ? path.join(process.resourcesPath, 'backend')
    : path.resolve(__dirname, '../../backend');

  const runPy = path.join(backendDir, 'run.py');
  if (!fs.existsSync(runPy)) return;

  // 打包后将真实数据目录指向系统 userData，避免写入只读 resources 目录，确保所有数据为真实持久化数据
  const dataDir = app.isPackaged
    ? path.join(app.getPath('userData'), 'shadowwins-data')
    : path.join(backendDir, 'data');

  const pythonCmd = process.env.SHADOWWINS_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
  backendProc = spawn(pythonCmd, [runPy], {
    cwd: backendDir,
    env: {
      ...process.env,
      SHADOWWINS_PORT: String(BACKEND_PORT),
      SHADOWWINS_DATA_DIR: dataDir,
    },
    stdio: 'pipe',
  });

  backendProc.stdout?.on('data', (d) => process.stdout.write(`[backend] ${d}`));
  backendProc.stderr?.on('data', (d) => process.stderr.write(`[backend] ${d}`));

  for (let i = 0; i < 30; i++) {
    if (await isBackendReady()) break;
    await new Promise((r) => setTimeout(r, 350));
  }
}

async function createWindow(): Promise<void> {
  await ensureBackendRunning();

  mainWindow = new BrowserWindow({
    width: 1440,
    height: 920,
    minWidth: 1080,
    minHeight: 700,
    title: 'ShadowWins Studio — 影之诗2 连胜采集与卡组分析工坊',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  const prodHtml = app.isPackaged
    ? path.join(process.resourcesPath, 'frontend', 'index.html')
    : path.resolve(__dirname, '../../frontend/dist/index.html');

  if (!app.isPackaged && process.env.SHADOWWINS_DEV === '1') {
    await mainWindow.loadURL(DEV_FRONTEND_URL);
  } else if (fs.existsSync(prodHtml)) {
    await mainWindow.loadFile(prodHtml);
  } else {
    await mainWindow.loadURL(DEV_FRONTEND_URL);
  }

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

ipcMain.handle('svwb:sync-browser', async (_evt, url?: string) => {
  return syncSvwbCardsViaBrowser(url || 'https://svwbmeta.com/cards');
});

ipcMain.handle('svwb:sync-tier-browser', async (_evt, url?: string) => {
  return syncSvwbTierViaBrowser(url || 'https://svwbmeta.com/tier');
});

ipcMain.handle('svwb:sync-cr-browser', async (_evt, url?: string) => {
  return syncSvwbCrViaBrowser(url || 'https://svwbmeta.com/cr');
});

ipcMain.handle('shell:open-external', async (_evt, url: string) => {
  await shell.openExternal(url);
});

app.whenReady().then(createWindow);

app.on('window-all-closed', () => {
  if (backendProc) {
    backendProc.kill();
    backendProc = null;
  }
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
