import { contextBridge, ipcRenderer } from 'electron';

contextBridge.exposeInMainWorld('shadowwinsDesktop', {
  isElectron: true,
  syncSvwbCardsViaBrowser: (url?: string) => ipcRenderer.invoke('svwb:sync-browser', url),
  openExternal: (url: string) => ipcRenderer.invoke('shell:open-external', url),
});
