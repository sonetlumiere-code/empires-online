package city_test

import (
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/empires-online/empires-online/services/game-server/internal/domain/city"
	"github.com/empires-online/empires-online/services/game-server/internal/game/world"
)

// Los huecos de SPEC-CITY-SCALE §4.1. Los números van como literales, no como
// las constantes del paquete: son los de la spec.

// RN-SCALE-001: la zona urbana es un 7 × 7 centrado en el tile del centro.
func TestElBloqueUrbanoEsDeSietePorSiete(t *testing.T) {
	c := &city.City{CenterX: 20, CenterY: 40}
	assert.Equal(t, world.Rect{MinX: 17, MinY: 37, MaxX: 23, MaxY: 43}, c.UrbanRect())
	minX, minY, maxX, maxY := c.UrbanBounds()
	assert.Equal(t, [4]int32{17, 37, 23, 43}, [4]int32{minX, minY, maxX, maxY})
	assert.True(t, c.Occupies(17, 43))
	assert.False(t, c.Occupies(16, 40))
	assert.False(t, c.IsAdjacent(17, 37), "dentro no es adyacente")
	assert.True(t, c.IsAdjacent(16, 36), "la esquina del anillo")
	assert.True(t, c.IsAdjacent(24, 40))
	assert.False(t, c.IsAdjacent(25, 40))
}

// RN-SCALE-002: cuatro esquinas de 2 × 2 y cuatro lados de 3 × 2, con el ancla
// en su tile más cercano al centro.
func TestLosOchoHuecosYSusAnclas(t *testing.T) {
	c := &city.City{CenterX: 20, CenterY: 40}
	assert.Equal(t, []city.Slot{
		{Anchor: world.Tile{X: 22, Y: 40}, Rect: world.Rect{MinX: 22, MinY: 39, MaxX: 23, MaxY: 41}},
		{Anchor: world.Tile{X: 18, Y: 40}, Rect: world.Rect{MinX: 17, MinY: 39, MaxX: 18, MaxY: 41}},
		{Anchor: world.Tile{X: 20, Y: 42}, Rect: world.Rect{MinX: 19, MinY: 42, MaxX: 21, MaxY: 43}},
		{Anchor: world.Tile{X: 20, Y: 38}, Rect: world.Rect{MinX: 19, MinY: 37, MaxX: 21, MaxY: 38}},
		{Anchor: world.Tile{X: 22, Y: 42}, Rect: world.Rect{MinX: 22, MinY: 42, MaxX: 23, MaxY: 43}},
		{Anchor: world.Tile{X: 18, Y: 38}, Rect: world.Rect{MinX: 17, MinY: 37, MaxX: 18, MaxY: 38}},
		{Anchor: world.Tile{X: 22, Y: 38}, Rect: world.Rect{MinX: 22, MinY: 37, MaxX: 23, MaxY: 38}},
		{Anchor: world.Tile{X: 18, Y: 42}, Rect: world.Rect{MinX: 17, MinY: 42, MaxX: 18, MaxY: 43}},
	}, c.Slots())
	for _, s := range c.Slots() {
		assert.True(t, s.Rect.Contains(s.Anchor))
		for _, x := range s.Rect.Tiles() {
			assert.GreaterOrEqual(t, world.RectAround(x, 0).DistanceTo(c.Center()),
				world.RectAround(s.Anchor, 0).DistanceTo(c.Center()), "%s no está más cerca que el ancla", x)
		}
	}
}

// INV-CITY-027, RN-SCALE-002: el centro y los ocho huecos cubren el bloque
// entero sin compartir un solo tile y sin salirse de él.
func TestLosNueveHuecosParticionanElBloque(t *testing.T) {
	c := &city.City{CenterX: 20, CenterY: 40}
	dueno := map[world.Tile]int{}
	rects := []world.Rect{city.CenterRectAt(c.Center())}
	for _, s := range c.Slots() {
		rects = append(rects, s.Rect)
	}
	require.Len(t, rects, 9)
	for i, r := range rects {
		for _, x := range r.Tiles() {
			otro, repetido := dueno[x]
			assert.False(t, repetido, "%s es de los huecos %d y %d", x, otro, i)
			assert.True(t, c.Occupies(x.X, x.Y), "%s se sale del bloque", x)
			dueno[x] = i
		}
	}
	assert.Len(t, dueno, 49)
}

// RN-SCALE-003: sólo las ocho anclas son anclas.
func TestSoloLasAnclasDanHueco(t *testing.T) {
	c := &city.City{CenterX: 20, CenterY: 40}
	anclas := 0
	for _, x := range c.UrbanRect().Grow(2).Tiles() {
		dx, dy := x.X-20, x.Y-40
		esperada := (dx == 0 || dx == 2 || dx == -2) && (dy == 0 || dy == 2 || dy == -2) && (dx != 0 || dy != 0)
		_, ok := c.SlotAt(x)
		assert.Equal(t, esperada, ok, "%s", x)
		if ok {
			anclas++
		}
	}
	assert.Equal(t, 8, anclas)
}
