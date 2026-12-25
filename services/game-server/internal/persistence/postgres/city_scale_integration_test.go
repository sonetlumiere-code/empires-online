//go:build integration

package postgres_test

import (
	"context"
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/empires-online/empires-online/services/game-server/internal/domain/building"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/city"
	"github.com/empires-online/empires-online/services/game-server/internal/game/world"
	"github.com/empires-online/empires-online/services/game-server/internal/persistence/postgres"
	"github.com/empires-online/empires-online/services/game-server/migrations"
)

// La migración 000034 (SPEC-CITY-SCALE §4.6, RN-SCALE-009). Sólo mueve datos, así
// que su SQL se corre sobre filas puestas a mano, sin tocar schema_migrations.

func correrMigracion(t *testing.T, ctx context.Context, store *postgres.Store, fichero string) {
	t.Helper()
	sql, err := migrations.FS.ReadFile(fichero)
	require.NoError(t, err)
	_, err = store.Pool().Exec(ctx, string(sql))
	require.NoError(t, err, fichero)
}

// Dos ciudades a la separación mínima con sus ocho sitios de antes de E48
// ocupados, su muralla y un derribado en el mismo sitio que una casa en pie. La
// ida lleva cada edificio al ancla de su esquina o su lado, con
// buildings_unique_tile puesto durante todo el UPDATE; la vuelta deja la tabla
// como estaba; y el índice sigue sin admitir dos en pie en un ancla
// (INV-CITY-027).
func TestLaMigracionDeEscalaLlevaCadaEdificioASuAncla(t *testing.T) {
	store, ctx := newTestStore(t)
	_, _, _, _, bootstrapper := newRepos(store)
	centros := map[int64]world.Tile{}
	for i, centro := range []world.Tile{{X: 20, Y: 20}, {X: 44, Y: 20}} {
		alta, err := bootstrapper.Create(ctx, bootstrapRequest([]string{"escala_uno", "escala_dos"}[i], centro))
		require.NoError(t, err)
		centros[alta.City.ID] = centro
	}
	insertar := func(cityID int64, tipo building.Type, x, y int32, estado building.Status, req string) (int64, error) {
		var id int64
		err := store.Pool().QueryRow(ctx,
			`INSERT INTO buildings (city_id, type, x, y, status, completes_at_ms, request_id)
			 VALUES ($1, $2, $3, $4, $5, 1, $6) RETURNING id`, cityID, string(tipo), x, y, string(estado), req).Scan(&id)
		return id, err
	}
	viejos := map[int64]world.Tile{} // desplazamiento de cada edificio antes de la ida
	ciudadDe := map[int64]int64{}
	for cityID, centro := range centros {
		n := 0
		pone := func(tipo building.Type, off world.Tile, estado building.Status) {
			id, err := insertar(cityID, tipo, centro.X+off.X, centro.Y+off.Y, estado, "req-"+string(rune('a'+n)))
			require.NoError(t, err)
			viejos[id], ciudadDe[id] = off, cityID
			n++
		}
		for dy := int32(-1); dy <= 1; dy++ {
			for dx := int32(-1); dx <= 1; dx++ {
				if dx != 0 || dy != 0 {
					pone(building.TypeHouse, world.Tile{X: dx, Y: dy}, building.StatusComplete)
				}
			}
		}
		pone(building.TypeWall, world.Tile{}, building.StatusComplete)
		pone(building.TypeHouse, world.Tile{X: 1, Y: -1}, building.StatusDestroyed)
	}
	sitios := func() map[int64]world.Tile {
		rows, err := store.Pool().Query(ctx, `SELECT id, x, y FROM buildings`)
		require.NoError(t, err)
		defer rows.Close()
		out := map[int64]world.Tile{}
		for rows.Next() {
			var id int64
			var at world.Tile
			require.NoError(t, rows.Scan(&id, &at.X, &at.Y))
			out[id] = at
		}
		require.NoError(t, rows.Err())
		return out
	}
	antes := sitios()
	require.Len(t, antes, 20)

	correrMigracion(t, ctx, store, "000034_city_scale.up.sql")
	for id, at := range sitios() {
		centro, off := centros[ciudadDe[id]], viejos[id]
		assert.Equal(t, world.Tile{X: centro.X + 2*off.X, Y: centro.Y + 2*off.Y}, at, "edificio %d", id)
		if off == (world.Tile{}) {
			continue // la muralla no se mueve
		}
		c := city.City{CenterX: centro.X, CenterY: centro.Y}
		_, ok := c.SlotAt(at)
		assert.True(t, ok, "%s es el ancla de un hueco", at)
	}

	// INV-CITY-027 en la base: un ancla, un edificio en pie.
	for cityID, centro := range centros {
		_, err := insertar(cityID, building.TypeHouse, centro.X+2, centro.Y-2, building.StatusComplete, "req-otra")
		assert.True(t, postgres.IsUniqueViolation(err), "%v", err)
	}

	correrMigracion(t, ctx, store, "000034_city_scale.down.sql")
	assert.Equal(t, antes, sitios(), "la vuelta deshace la ida")
	correrMigracion(t, ctx, store, "000034_city_scale.up.sql")
}
