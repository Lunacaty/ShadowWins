import { contextBridge, ipcRenderer } from 'electron';

contextBridge.exposeInMainWorld('shadowwinsDesktop', {
  isElectron: true,
  syncSvwbCardsViaBrowser: (url?: string) => ipcRenderer.invoke('svwb:sync-browser', url),
  syncSvwbTierViaBrowser: (url?: string) => ipcRenderer.invoke('svwb:sync-tier-browser', url),
  syncSvwbCrViaBrowser: (url?: string) => ipcRenderer.invoke('svwb:sync-cr-browser', url),
  openExternal: (url: string) => ipcRenderer.invoke('shell:open-external', url),
});
