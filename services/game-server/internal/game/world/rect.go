package world

// Rect es un rectángulo de tiles con los dos extremos dentro.
type Rect struct{ MinX, MinY, MaxX, MaxY int32 }

// RectAround es el cuadrado de semilado `radius` centrado en un tile.
func RectAround(center Tile, radius int32) Rect {
	return Rect{
		MinX: center.X - radius, MinY: center.Y - radius,
		MaxX: center.X + radius, MaxY: center.Y + radius,
	}
}

// Contains dice si el tile cae dentro.
func (r Rect) Contains(t Tile) bool {
	return t.X >= r.MinX && t.X <= r.MaxX && t.Y >= r.MinY && t.Y <= r.MaxY
}

// Intersects dice si los dos rectángulos comparten algún tile.
func (r Rect) Intersects(o Rect) bool {
	return r.MinX <= o.MaxX && o.MinX <= r.MaxX && r.MinY <= o.MaxY && o.MinY <= r.MaxY
}

// Grow lo extiende `n` tiles por los cuatro lados.
func (r Rect) Grow(n int32) Rect {
	return Rect{MinX: r.MinX - n, MinY: r.MinY - n, MaxX: r.MaxX + n, MaxY: r.MaxY + n}
}

// DistanceTo es la distancia Chebyshev del tile al rectángulo: 0 dentro de él,
// y fuera la que hay a su tile más cercano.
func (r Rect) DistanceTo(t Tile) int32 {
	dx := max(r.MinX-t.X, t.X-r.MaxX, 0)
	dy := max(r.MinY-t.Y, t.Y-r.MaxY, 0)
	return max(dx, dy)
}

// Tiles son los tiles del rectángulo, por filas: en orden (y, x).
func (r Rect) Tiles() []Tile {
	if r.MaxX < r.MinX || r.MaxY < r.MinY {
		return nil
	}
	out := make([]Tile, 0, int(r.MaxX-r.MinX+1)*int(r.MaxY-r.MinY+1))
	for y := r.MinY; y <= r.MaxY; y++ {
		for x := r.MinX; x <= r.MaxX; x++ {
			out = append(out, Tile{X: x, Y: y})
		}
	}
	return out
}
