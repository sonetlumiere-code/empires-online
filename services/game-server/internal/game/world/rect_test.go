package world

import (
	"testing"

	"github.com/stretchr/testify/assert"
)

func TestRectMideYRecorreConLosExtremosDentro(t *testing.T) {
	r := Rect{MinX: 2, MinY: 3, MaxX: 3, MaxY: 5}
	assert.True(t, r.Contains(Tile{X: 3, Y: 5}))
	assert.False(t, r.Contains(Tile{X: 4, Y: 5}))

	assert.Zero(t, r.DistanceTo(Tile{X: 2, Y: 4}), "dentro")
	assert.Equal(t, int32(1), r.DistanceTo(Tile{X: 1, Y: 2}), "la esquina, en diagonal")
	assert.Equal(t, int32(4), r.DistanceTo(Tile{X: 7, Y: 4}))
	assert.Equal(t, int32(5), r.DistanceTo(Tile{X: 0, Y: 10}), "la mayor de las dos")

	assert.Equal(t, []Tile{{2, 3}, {3, 3}, {2, 4}, {3, 4}, {2, 5}, {3, 5}}, r.Tiles(), "por filas")
	assert.Empty(t, Rect{MinX: 1, MaxX: 0}.Tiles())
	assert.Equal(t, Rect{MinX: 1, MinY: 2, MaxX: 4, MaxY: 6}, r.Grow(1))
	assert.Equal(t, Rect{MinX: 7, MinY: 7, MaxX: 13, MaxY: 13}, RectAround(Tile{X: 10, Y: 10}, 3))

	assert.True(t, r.Intersects(Rect{MinX: 3, MinY: 5, MaxX: 9, MaxY: 9}), "comparten (3,5)")
	assert.False(t, r.Intersects(Rect{MinX: 4, MinY: 3, MaxX: 9, MaxY: 5}))
}
