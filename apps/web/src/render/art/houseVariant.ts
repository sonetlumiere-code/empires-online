/**
 * Qué casa toca a cada hueco de una ciudad (SPEC-BUILDING-VARIANTS §4.1, RN-LOOK-034). Puro: sale
 * de la ciudad y del hueco, así que cada cliente pinta la misma, y sigue siendo la misma tras
 * recargar o con otra vida. Es dibujo: para el servidor todas son `HOUSE`.
 */
import type { HouseSlot } from '../sceneData';
import { IMAGE_HOUSES, TURNED_HOUSE } from './imageNames';
import { latticeHash } from './noise';

/** La casa de siempre: la de las obras y la de respaldo (RN-LOOK-036). */
export const CLASSIC_HOUSE = 'house';
/** Las cuatro casas de un hueco: la de siempre y las tres nuevas. */
export const HOUSE_KINDS = [CLASSIC_HOUSE, ...IMAGE_HOUSES] as const;
export type HouseKind = (typeof HOUSE_KINDS)[number] | typeof TURNED_HOUSE;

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
  if (i < 0) return CLASSIC_HOUSE;
  const kind = orderOf(slot.cityId)[i % HOUSE_KINDS.length] as HouseKind;
  return kind === CLASSIC_HOUSE && looksRight(slot) ? TURNED_HOUSE : kind;
}

/**
 * Si la casa de siempre va girada (Q2): la puerta da a la calle de su lado, a la derecha en la
 * mitad derecha de la pantalla y a la izquierda en la otra; de los dos huecos del eje, gira el de
 * delante. Así, las dos casas de siempre de una ciudad, que están enfrentadas, nunca miran igual.
 */
const looksRight = ({ dx, dy }: HouseSlot): boolean => dx > dy || (dx === dy && dx > 0);
