// Igual nas duas versões: personagens, atuação e câmera. Cena de exemplo, sem fala.
import { cameraPorChaves } from '/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/cartoon/camada.js';
import { desenharPalito, estadoNoTempo } from '/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/cartoon/palito.js';
const pisca = (t, k) => ((t + k) % 3.1) < 0.12;
const PROFISSIONAL = [{ t: 0, expr: 'neutro', olhar: 0.7 }, { t: 1.6, expr: 'feliz', olhar: 0.7 }];
const PACIENTE = [{ t: 0, expr: 'culpa', olhar: -0.7 }, { t: 2.2, expr: 'surpreso', olhar: -0.7 }, { t: 3.0, expr: 'feliz', olhar: -0.7 }];
const ator = (pessoa, linha, k) => (g, t, extra = {}) => { const e = estadoNoTempo(linha, t); desenharPalito(g, { pessoa, ...e, ...extra, poseAntes: extra.pose ?? e.poseAntes, t: t + k, piscar: pisca(t, k) }); };
export const profissional = ator('profissional', PROFISSIONAL, 0.9), paciente = ator('paciente', PACIENTE, 2.1);
export const mover = cameraPorChaves([
  { t: 0, pos: [0.75, 1.5, 3.2], olhar: [0.12, 0.95, -2.2], fov: 42 },
  { t: 5, pos: [0.12, 1.42, 2.95], olhar: [0.3, 1.0, -2.2], fov: 42 },
], { entrada: 0.4, saida: 0.8 });
