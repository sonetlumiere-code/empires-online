package main

import (
	"bytes"
	"testing"

	"github.com/jackc/pgx/v5"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/empires-online/empires-online/services/game-server/internal/domain/city"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/safezone"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/unit"
	"github.com/empires-online/empires-online/services/game-server/internal/game/world"
)

// SPEC-CITY-SCALE Q5: el informe señala cada clase de problema en su ciudad y
// deja en paz a la que no tiene ninguno. El mundo es de hierba, con agua en los
// ocho tiles del anillo de la ciudad 2 —pero no en su bloque—, un tile de agua en
// el bloque de la 3, la 4 pegada al borde y una zona segura que entra dos
// columnas en el bloque de la 5.
func TestElInformeSenalaCadaProblema(t *testing.T) {
	const lado = 160
	terrain := make([]byte, lado*lado)
	pinta := func(at world.Tile, tt world.TerrainType) { terrain[int(at.Y)*lado+int(at.X)] = byte(tt) }
	ciudad := func(id int64, x, y int32) *city.City {
		return &city.City{ID: id, Name: "C", CenterX: x, CenterY: y}
	}
	sana, sinAnillo := ciudad(1, 30, 30), ciudad(2, 70, 30)
	conAgua, enElBorde, enZona := ciudad(3, 110, 30), ciudad(4, 2, 80), ciudad(5, 70, 80)
	for _, x := range city.SpawnTilesAround(sinAnillo.Center()) {
		pinta(x, world.Water)
	}
	pinta(world.Tile{X: 113, Y: 33}, world.Water)
	bosque := world.Rect{MinX: 72, MinY: 78, MaxX: 80, MaxY: 82}
	for _, x := range bosque.Tiles() {
		pinta(x, world.Forest)
	}
	w, err := world.New(lado, lado, 32, 1, terrain)
	require.NoError(t, err)
	zonas, rep, err := safezone.BuildIndex([]safezone.Zone{{ID: 1, Name: "z", Type: safezone.DenseForest,
		MinX: bosque.MinX, MinY: bosque.MinY, MaxX: bosque.MaxX, MaxY: bosque.MaxY}}, w)
	require.NoError(t, err)
	require.Empty(t, rep.Rejected)

	unidad := func(x, y int32, st unit.Status) *unit.Unit { return &unit.Unit{X: x, Y: y, Status: st} }
	unidades := []*unit.Unit{
		unidad(32, 30, unit.StatusIdle),       // el anillo viejo: hoy fuera, mañana dentro
		unidad(33, 33, unit.StatusMoving),     // la esquina del bloque
		unidad(34, 30, unit.StatusIdle),       // el anillo nuevo
		unidad(30, 31, unit.StatusGarrisoned), // no está en el mapa
	}

	fs := inspect(w, []*city.City{sana, sinAnillo, conAgua, enElBorde, enZona}, unidades, zonas)
	require.Len(t, fs, 5)
	assert.False(t, fs[0].Problem())
	assert.Equal(t, 2, fs[0].UnitsInside)

	assert.True(t, fs[1].NoRing)
	assert.Zero(t, fs[1].BadTiles)
	assert.False(t, fs[2].NoRing)
	assert.Equal(t, 1, fs[2].BadTiles)
	assert.Equal(t, 7, fs[3].BadTiles, "una columna entera fuera del mundo")
	assert.Equal(t, 2*5, fs[4].SafeTiles)
	assert.Equal(t, 1, fs[4].SafeRing)

	var out bytes.Buffer
	assert.Equal(t, 4, write(&out, fs))
	assert.Contains(t, out.String(), "ciudad 2 «C» en (70,30): ningún tile transitable")
	assert.Contains(t, out.String(), "5 ciudades en pie, 4 con problema para el bloque de 7 × 7; 2 unidades")
}

// La conexión del informe es de sólo lectura, sin perder lo que la URL ya traía.
func TestLaConexionDelInformeEsDeSoloLectura(t *testing.T) {
	dsn, err := readOnlyURL("postgres://u:x@localhost:1/base?sslmode=disable")
	require.NoError(t, err)
	cfg, err := pgx.ParseConfig(dsn)
	require.NoError(t, err)
	assert.Equal(t, "on", cfg.RuntimeParams["default_transaction_read_only"])
	assert.Equal(t, "base", cfg.Database)
	assert.Nil(t, cfg.TLSConfig)

	_, err = readOnlyURL("no es una url")
	assert.Error(t, err)
}
