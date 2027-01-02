// The window Dead Frost runs in. The game itself is the same one as on the web, served from app/ without a network.
const {app, BrowserWindow, protocol, Menu, shell} = require('electron'), fs = require('node:fs/promises'), path = require('node:path');
const ROOT = path.join(__dirname, 'app'), TYPES = {html: 'text/html', js: 'text/javascript', json: 'application/json', css: 'text/css', webp: 'image/webp', woff2: 'font/woff2', bin: 'application/octet-stream'};
protocol.registerSchemesAsPrivileged([{scheme: 'frost', privileges: {standard: true, secure: true, supportFetchAPI: true, corsEnabled: true, stream: true}}]);
app.commandLine.appendSwitch('force_high_performance_gpu'); app.commandLine.appendSwitch('disable-renderer-backgrounding');
if (!app.requestSingleInstanceLock()) app.quit();
let win = null; app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus() } });
app.whenReady().then(() => {
  protocol.handle('frost', async q => { const f = path.normalize(path.join(ROOT, decodeURIComponent(new URL(q.url).pathname === '/' ? '/index.html' : new URL(q.url).pathname))); if (!f.startsWith(ROOT + path.sep)) return new Response('', {status: 403}); try { return new Response(await fs.readFile(f), {headers: {'content-type': TYPES[f.split('.').pop()] || 'application/octet-stream'}}) } catch { return new Response('', {status: 404}) } });
  Menu.setApplicationMenu(null);
  win = new BrowserWindow({width: 1280, height: 800, minWidth: 800, minHeight: 500, backgroundColor: '#05080e', show: false, fullscreen: !process.env.FROST_WINDOW, autoHideMenuBar: true, title: 'Dead Frost', webPreferences: {contextIsolation: true, nodeIntegration: false, sandbox: true, backgroundThrottling: false, devTools: !app.isPackaged}});
  win.once('ready-to-show', () => win.show()); win.webContents.setWindowOpenHandler(({url}) => { if (/^https:\/\//.test(url)) shell.openExternal(url); return {action: 'deny'} }); win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith('frost://')) e.preventDefault() });
  win.webContents.on('before-input-event', (e, i) => { if (i.type === 'keyDown' && (i.key === 'F11' || i.key === 'Enter' && i.alt)) { win.setFullScreen(!win.isFullScreen()); e.preventDefault() } });
  win.loadURL('frost://game/');
});
app.on('window-all-closed', () => app.quit());
