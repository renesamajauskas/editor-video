// Objetos de mesa para o cartoon realista: notebook com teclas e mouse. Sem marca. Unidade: metro.
//   const nb = notebook(k, { x, y, z, dir });   y: tampo da mesa; z: centro da base; dir: 1 se quem usa olha para +z
//   const mouse = mouse3d(k, { x, y, z, dir, tapete });   mover por mouse.position (arrasta) e mouse.rotation.y
// Tela do notebook: nb.tela.material.
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const kit = ({ THREE }) => ({ std: (o) => new THREE.MeshStandardMaterial(o),
  add: (pai, geo, mat, x, y, z) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; pai.add(m); return m; } });

export function notebook(k, { x, y, z, dir = 1, abertura = 0.3, luzTela = '#dfe9e2' }) {
  const { THREE, cena } = k, { std, add } = kit(k), g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = dir > 0 ? 0 : Math.PI; cena.add(g);
  const alu = std({ color: '#c9ccd0', metalness: 0.85, roughness: 0.35 }), preto = std({ color: '#24282c', roughness: 0.55 });
  add(g, new RoundedBoxGeometry(0.34, 0.016, 0.24, 4, 0.007), alu, 0, 0.008, 0);
  const tecla = new RoundedBoxGeometry(0.0195, 0.006, 0.0185, 2, 0.002);
  for (let l = 0; l < 5; l++) for (let c = 0; c < 13; c++) add(g, tecla, preto, -0.1434 + c * 0.0239, 0.0185, 0.085 - l * 0.0235);
  add(g, new RoundedBoxGeometry(0.1, 0.002, 0.06, 2, 0.001), std({ color: '#b9bdc2', metalness: 0.7, roughness: 0.3 }), 0, 0.0165, -0.078);
  const tampa = new THREE.Group(); tampa.position.set(0, 0.016, 0.118); tampa.rotation.x = abertura; g.add(tampa);
  add(tampa, new RoundedBoxGeometry(0.34, 0.225, 0.008, 3, 0.004), alu, 0, 0.1125, 0);
  const tela = add(tampa, new THREE.PlaneGeometry(0.32, 0.2), new THREE.MeshBasicMaterial({ color: luzTela }), 0, 0.114, -0.0045); tela.rotation.y = Math.PI; tela.castShadow = false;
  return { x, y, z, grupo: g, tela };
}

export function mouse3d(k, { x, y, z, dir = 1, cor = '#f3f3ef', tapete = null }) {
  const { THREE, cena } = k, { std, add } = kit(k), g = new THREE.Group(); g.position.set(x, y + (tapete ? 0.004 : 0), z); g.rotation.y = dir > 0 ? 0 : Math.PI; cena.add(g);
  const geo = new THREE.SphereGeometry(1, 64, 40); geo.scale(0.032, 0.034, 0.056); const p = geo.attributes.position; for (let i = 0; i < p.count; i++) if (p.getY(i) < 0) p.setY(i, p.getY(i) * 0.12); geo.computeVertexNormals();
  add(g, geo, new THREE.MeshPhysicalMaterial({ color: cor, roughness: 0.3, clearcoat: 0.6 }), 0, 0.005, 0);
  add(g, new THREE.TorusGeometry(0.0055, 0.003, 12, 24), std({ color: '#24282c', roughness: 0.55 }), 0, 0.0335, 0.03).rotation.y = Math.PI / 2;
  if (tapete) add(cena, new RoundedBoxGeometry(0.26, 0.004, 0.24, 2, 0.002), std({ color: tapete, roughness: 0.95 }), x, y + 0.002, z + dir * 0.01);
  return g;
}
