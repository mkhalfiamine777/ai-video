import { create } from 'zustand';

export const useStore = create((set) => ({
  prompt: '',
  setPrompt: (text) => set({ prompt: text }),
  
  quality: 'ultra_safe',
  setQuality: (q) => set({ quality: q }),
  
  isGenerating: false,
  progress: 0,
  statusMsg: '',
  jobId: null,
  videoReady: false,
  errorMsg: '',
  
  // Realtime actions
  startJob: (id) => set({ isGenerating: true, jobId: id, progress: 0, statusMsg: 'جاري تسخين محرك الذكاء الاصطناعي...', videoReady: false, errorMsg: '' }),
  updateProgress: (pct, msg) => set({ progress: pct, statusMsg: msg }),
  jobDone: () => set({ isGenerating: false, progress: 100, statusMsg: 'اكتمل بنجاح!', videoReady: true, errorMsg: '' }),
  jobError: (msg) => set({ isGenerating: false, statusMsg: '', errorMsg: msg }),
  reset: () => set({ isGenerating: false, progress: 0, statusMsg: '', jobId: null, videoReady: false, prompt: '', errorMsg: '' })
}));
