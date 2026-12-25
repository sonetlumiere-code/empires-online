package city

import "github.com/empires-online/empires-online/services/game-server/internal/game/world"

// Los huecos del bloque urbano (SPEC-CITY-SCALE §4.1, ADR-055 §2). El cliente y
// los bots llevan la misma tabla en packages/protocol (cityLayout.ts); un
// contract test las compara (RN-SCALE-010).

const (
	// centerRadius es el semilado del hueco del centro urbano: 3 × 3.
	centerRadius int32 = 1
	// slotStep es la distancia del ancla de un hueco al centro en cada eje en
	// que no es 0: justo fuera del hueco central.
	slotStep = centerRadius + 1
)

// ringOffsets es el orden fijo de los ocho puntos cardinales a distancia r: este,
// oeste, sur, norte y las diagonales. No depende de ningún mapa.
func ringOffsets(r int32) [8]world.Tile {
	return [8]world.Tile{
		{X: r, Y: 0}, {X: -r, Y: 0},
		{X: 0, Y: r}, {X: 0, Y: -r},
		{X: r, Y: r}, {X: -r, Y: -r},
		{X: r, Y: -r}, {X: -r, Y: r},
	}
}

// Slot es un hueco de alrededor del centro urbano. Un edificio lo ocupa entero
// y se guarda por su ancla (RN-SCALE-002, RN-SCALE-003).
type Slot struct {
	// Anchor es su tile más cercano al centro de la ciudad.
	Anchor world.Tile
	// Rect son los tiles que ocupa.
	Rect world.Rect
}

// slotSpan es lo que ocupa un hueco en un eje, según el desplazamiento de su
// ancla en ese eje: el ancho del centro si es 0, y si no, hasta el borde del
// bloque.
func slotSpan(d int32) (from, to int32) {
	switch {
	case d == 0:
		return -centerRadius, centerRadius
	case d > 0:
		return slotStep, UrbanRadius
	default:
		return -UrbanRadius, -slotStep
	}
}

// SlotsAround son los ocho huecos de una ciudad con ese centro, en el orden de
// su tabla.
func SlotsAround(center world.Tile) []Slot {
	offsets := ringOffsets(slotStep)
	out := make([]Slot, len(offsets))
	for i, o := range offsets {
		x0, x1 := slotSpan(o.X)
		y0, y1 := slotSpan(o.Y)
		out[i] = Slot{
			Anchor: world.Tile{X: center.X + o.X, Y: center.Y + o.Y},
			Rect: world.Rect{
				MinX: center.X + x0, MinY: center.Y + y0,
				MaxX: center.X + x1, MaxY: center.Y + y1,
			},
		}
	}
	return out
}

// CenterRectAt es el hueco del centro urbano de una ciudad con ese centro.
func CenterRectAt(center world.Tile) world.Rect { return world.RectAround(center, centerRadius) }

// Slots son los ocho huecos de la ciudad.
func (c *City) Slots() []Slot { return SlotsAround(c.Center()) }

// SlotAt devuelve el hueco cuya ancla es ese tile, o false si no es un ancla de
// la ciudad (RN-SCALE-003).
func (c *City) SlotAt(anchor world.Tile) (Slot, bool) {
	for _, s := range c.Slots() {
		if s.Anchor == anchor {
			return s, true
		}
	}
	return Slot{}, false
}
