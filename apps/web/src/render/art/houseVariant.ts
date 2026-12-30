/**
 * Qué casa toca a cada hueco de una ciudad (SPEC-BUILDING-VARIANTS §4.1, RN-LOOK-034). Puro: sale
 * de la ciudad y del hueco, así que cada cliente pinta la misma, y sigue siendo la misma tras
 * recargar o con otra vida. Es dibujo: para el servidor todas son `HOUSE`.
 */
import type { HouseSlot } from '../sceneData';
import { IMAGE_HOUSES } from './imageNames';
import { latticeHash } from './noise';

/** La casa de siempre: la de las obras y la de respaldo (RN-LOOK-036). */
export const CLASSIC_HOUSE = 'house';
/** Las cuatro casas de un hueco: la de siempre y las tres nuevas. */
export const HOUSE_KINDS = [CLASSIC_HOUSE, ...IMAGE_HOUSES] as const;
export type HouseKind = (typeof HOUSE_KINDS)[number];

/** Los ocho huecos en el orden en que rodean el centro, por el signo de su desplazamiento. */
const RING = ['1,0', '1,1', '0,1', '-1,1', '-1,0', '-1,-1', '0,-1', '1,-1'];

/** Las cuatro casas barajadas por la ciudad: en qué orden da la vuelta. */
function orderOf(cityId: number): HouseKind[] {
  const out: HouseKind[] = [...HOUSE_KINDS];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(latticeHash(cityId, i, 53) * (i + 1));
    [out[i], out[j]] = [out[j] as HouseKind, out[i] as HouseKind];
  }
  return out;
}

/**
 * La casa de un hueco. Las cuatro se turnan alrededor del centro, así que dos huecos que se tocan
 * (también en diagonal) nunca llevan la misma; sólo se repite la del hueco de enfrente. Sin su
 * ciudad a la vista no se sabe el hueco: la de siempre.
 */
export function houseKindOf(slot: HouseSlot | null | undefined): HouseKind {
  if (!slot) return CLASSIC_HOUSE;
  const i = RING.indexOf(`${Math.sign(slot.dx)},${Math.sign(slot.dy)}`);
  return i < 0 ? CLASSIC_HOUSE : (orderOf(slot.cityId)[i % HOUSE_KINDS.length] as HouseKind);
}
