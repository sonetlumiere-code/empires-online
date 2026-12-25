package protocol_test

import (
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/empires-online/empires-online/services/game-server/internal/domain/building"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/city"
	"github.com/empires-online/empires-online/services/game-server/internal/game/world"
	"github.com/empires-online/empires-online/services/game-server/internal/protocol"
)

// Contrato de SPEC-CITY-SCALE §4.7 (RN-SCALE-010): la tabla de huecos que
// exporta packages/protocol es la geometría del dominio. Una ciudad en otro
// centro que (0,0) prueba además que la tabla va en desplazamientos.
func TestLaTablaDeHuecosEsLaDelDominio(t *testing.T) {
	tabla, err := protocol.ExportedCityLayout()
	require.NoError(t, err)

	centro := world.Tile{X: 40, Y: 25}
	c := &city.City{CenterX: centro.X, CenterY: centro.Y}
	rect := func(r world.Rect) protocol.CityRect {
		return protocol.CityRect{MinDX: r.MinX - centro.X, MinDY: r.MinY - centro.Y, MaxDX: r.MaxX - centro.X, MaxDY: r.MaxY - centro.Y}
	}
	off := func(x world.Tile) protocol.CityOffset {
		return protocol.CityOffset{DX: x.X - centro.X, DY: x.Y - centro.Y}
	}

	assert.Equal(t, city.UrbanRadius, tabla.UrbanRadius)
	assert.Equal(t, city.SpawnRadius, tabla.SpawnRadius)
	assert.Equal(t, rect(city.CenterRectAt(centro)), tabla.Center)

	var anillo []protocol.CityOffset
	for _, x := range city.SpawnTilesAround(centro) {
		anillo = append(anillo, off(x))
	}
	assert.Equal(t, anillo, tabla.SpawnOffsets, "el anillo, en su orden")

	var huecos []protocol.CitySlotInfo
	for _, s := range c.Slots() {
		huecos = append(huecos, protocol.CitySlotInfo{Anchor: off(s.Anchor), Rect: rect(s.Rect)})
		b := building.Building{Type: building.TypeHouse, X: s.Anchor.X, Y: s.Anchor.Y}
		assert.Equal(t, s.Rect, b.Footprint(c), "la huella de un edificio es su hueco")
	}
	assert.Equal(t, huecos, tabla.Slots)
}
