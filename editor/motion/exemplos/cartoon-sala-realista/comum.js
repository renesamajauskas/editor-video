// O que é igual nas duas versões: personagem, atuação e caminho da câmera (cena da festa do Reel escapada-corrente).
import { cameraPorChaves } from '/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/cartoon/camada.js';
import { desenharPalito, estadoNoTempo, PELES } from '/Operacao/marketing/ferramentas/editor-video/editor/motion/motor/cartoon/palito.js';
const PESSOA = { pele: PELES[2], cabelo: '#1f1713', penteado: 'curto', camiseta: '#E07A5F', bermuda: '#2f3e55', tenis: '#f2f4f6' };
const LINHA = [{ t: 0, expr: 'rindo', pose: 'comendo', olhar: 0.2 }, { t: 1.4, expr: 'mastigando', pose: 'comendo' }, { t: 3.2, expr: 'satisfeito', pose: 'barriga' }];
export const desenhar = (g, t) => desenharPalito(g, { pessoa: PESSOA, ...estadoNoTempo(LINHA, t), t, piscar: ((t + 1.4) % 3.1) < 0.12 });
export const LUGAR = [-0.5, 0, -1.05];
export const mover = cameraPorChaves([
  { t: 0, pos: [0.55, 1.5, 2.7], olhar: [-0.15, 0.85, -1.4], fov: 46 },
  { t: 5, pos: [-0.35, 1.4, 1.85], olhar: [-0.32, 0.95, -1.3], fov: 46 },
], { entrada: 0.4, saida: 0.8 });
