package simulation_test

import (
	"testing"

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/empires-online/empires-online/services/game-server/internal/domain/building"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/city"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/deposit"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/unit"
	"github.com/empires-online/empires-online/services/game-server/internal/game/simulation"
	"github.com/empires-online/empires-online/services/game-server/internal/game/world"
	"github.com/empires-online/empires-online/services/game-server/internal/protocol"
)

// Tests de la ciudad a escala (SPEC-CITY-SCALE §9). La ciudad propia va en
// (10,10); la enemiga, en (20,40), con su bloque de (17,37) a (23,43) y su anillo
// a 4 del centro.

// amurallar bloquea la zona urbana de una ciudad, que el harness no levanta.
func (h *harness) amurallar(c *city.City) {
	h.t.Helper()
	r := c.UrbanRect()
	h.state.World().SetBlocked(r.MinX, r.MinY, r.MaxX, r.MaxY, true)
}

// anclasDe son las ocho anclas de una ciudad con ese centro, como literales de
// la spec y no como las de city.Slots.
func anclasDe(centro world.Tile) []world.Tile {
	var out []world.Tile
	for _, dy := range []int32{-2, 0, 2} {
		for _, dx := range []int32{-2, 0, 2} {
			if dx != 0 || dy != 0 {
				out = append(out, world.Tile{X: centro.X + dx, Y: centro.Y + dy})
			}
		}
	}
	return out
}

// RN-SCALE-003 e INV-CITY-027: se encarga en cada ancla y, con las ocho
// ocupadas, en ningún otro tile del bloque ni del anillo: ni encargo, ni cobro.
func TestSeEncargaEnCadaAnclaYEnNingunOtroTile(t *testing.T) {
	h := newHarness(t)
	h.darMadera(1_000)
	c := h.ciudad()
	for i, at := range anclasDe(c.Center()) {
		h.construir(at)
		require.Empty(t, h.codigos(), "%s", at)
		require.Len(t, h.economy.builds, i+1)
		assert.Equal(t, at, h.economy.builds[i].Building.Tile(), "se guarda el ancla")
	}
	h.tick()
	require.Equal(t, int64(1_000-8*30), h.madera())

	for _, at := range c.UrbanRect().Grow(1).Tiles() {
		h.rec.reset()
		h.construir(at)
		assert.Equal(t, []string{protocol.CodeInvalidTarget}, h.codigos(), "%s", at)
	}
	assert.Len(t, h.economy.builds, 8)
	assert.Equal(t, int64(1_000-8*30), h.madera())

	ocupados := map[world.Tile]bool{}
	for _, at := range anclasDe(c.Center()) {
		b, ok := h.state.BuildingAt(at)
		require.True(t, ok, "%s", at)
		for _, x := range b.Footprint(c).Tiles() {
			assert.False(t, ocupados[x], "%s lo ocupan dos edificios", x)
			assert.True(t, c.Occupies(x.X, x.Y), "%s se sale del bloque", x)
			ocupados[x] = true
		}
	}
	assert.Len(t, ocupados, 40)
}

// RN-SCALE-004: el edificio de cada hueco se golpea en el acto desde cualquier
// tile del anillo pegado a su hueco, y desde uno que no lo toca hay que andar.
func TestCadaHuecoSeGolpeaDesdeElBorde(t *testing.T) {
	for _, ancla := range anclasDe(centroEnemigo) {
		c := city.City{CenterX: centroEnemigo.X, CenterY: centroEnemigo.Y}
		casa := building.Building{Type: building.TypeHouse, X: ancla.X, Y: ancla.Y}
		pegados := 0
		for _, desde := range c.UrbanRect().Grow(1).Tiles() {
			if !c.IsAdjacent(desde.X, desde.Y) {
				continue
			}
			toca := casa.Footprint(&c).DistanceTo(desde) == 1
			h := newHarness(t)
			h.conectar()
			_, enemiga := conEnemigo(h)
			h.amurallar(enemiga)
			conCasa(h, enemiga, casaID, ancla, true)
			ponerUnidad(h, guerreroID, h.playerID, h.cityID, unit.TypeWarrior, desde, 60)

			h.derribar(guerreroID, casaID)
			require.Empty(t, h.codigos(), "%s desde %s", ancla, desde)
			_, anda := h.state.Movement(guerreroID)
			require.Equal(t, !toca, anda, "%s desde %s", ancla, desde)
			if toca {
				pegados++
				h.tick()
				hp, _ := vidaDe(h, casaID)
				assert.Equal(t, int32(142), hp, "%s desde %s", ancla, desde)
			}
		}
		esquina := ancla.X != centroEnemigo.X && ancla.Y != centroEnemigo.Y
		assert.Equal(t, map[bool]int{true: 7, false: 5}[esquina], pegados,
			"tiles del anillo que tocan el hueco de %s", ancla)
	}
}

// RN-SCALE-004: la muralla rodea la ciudad: el ariete la golpea sin moverse
// desde los 32 tiles del anillo, y desde uno más allá se acerca.
func TestLaMurallaSeGolpeaDesdeTodoElAnillo(t *testing.T) {
	c := city.City{CenterX: centroEnemigo.X, CenterY: centroEnemigo.Y}
	anillo := 0
	for _, desde := range c.UrbanRect().Grow(2).Tiles() {
		if c.Occupies(desde.X, desde.Y) {
			continue
		}
		h := newHarness(t)
		h.conectar()
		_, enemiga := conEnemigo(h)
		h.amurallar(enemiga)
		conMuralla(h, enemiga, true, 0)
		ponerAriete(h, arieteID, desde)

		h.derribar(arieteID, murallaID)
		require.Empty(t, h.codigos(), "%s", desde)
		_, anda := h.state.Movement(arieteID)
		assert.Equal(t, !c.IsAdjacent(desde.X, desde.Y), anda, "%s", desde)
		if !anda {
			anillo++
			h.tick()
			hp, _ := vidaDe(h, murallaID)
			assert.Equal(t, int32(1_460), hp, "%s", desde)
		}
	}
	assert.Equal(t, 32, anillo)
}

// RN-SCALE-006: con los valores por defecto, un guardia a tres tiles del borde
// del bloque (6 del centro) responde a un saqueo y a un asedio; a cuatro, no.
func TestLosGuardiasRespondenATresTilesDelBorde(t *testing.T) {
	for _, caso := range []struct {
		x        int32
		responde bool
	}{{26, true}, {27, false}} {
		h := newHarness(t)
		enemigo, ciudad, _ := conSaqueo(h, 200, world.Tile{X: 24, Y: 38})
		ponerUnidad(h, enemigoID, enemigo, ciudad.ID, unit.TypeWarrior, world.Tile{X: caso.x, Y: 40}, 60)
		h.saquear(guerreroID, ciudad.ID)
		require.True(t, h.tickHasta(50, func() bool { return len(h.combat.pillages) > 0 }))
		_, responde := h.state.Engaged(enemigoID)
		assert.Equal(t, caso.responde, responde, "saqueo, guardia en x=%d", caso.x)

		h = newHarness(t)
		enemigo, ciudad, _ = conAsedio(h, world.Tile{X: 22, Y: 36})
		ponerUnidad(h, enemigoID, enemigo, ciudad.ID, unit.TypeWarrior, world.Tile{X: caso.x, Y: 40}, 60)
		h.derribar(guerreroID, casaID)
		require.True(t, h.tickHasta(50, func() bool { hp, _ := vidaDe(h, casaID); return hp < 150 }))
		_, responde = h.state.Engaged(enemigoID)
		assert.Equal(t, caso.responde, responde, "asedio, guardia en x=%d", caso.x)
	}
}

// RN-SCALE-006 y la correa (SPEC-CITY-SCALE Q8): un guardia dentro del radio de
// respuesta responde también cuando el ataque llega por el lado contrario de la
// ciudad. El peor caso son esquinas opuestas: el guardia a 6 del centro y el
// saqueador en el anillo, a 10 de su puesto.
func TestUnGuardiaRespondeAlAtaquePorElLadoContrario(t *testing.T) {
	for _, caso := range []struct{ saqueador, guardia world.Tile }{
		{world.Tile{X: 16, Y: 40}, world.Tile{X: 26, Y: 40}},
		{world.Tile{X: 16, Y: 36}, world.Tile{X: 26, Y: 46}},
	} {
		h := newHarness(t)
		enemigo, ciudad, _ := conSaqueo(h, 200, caso.saqueador)
		ponerUnidad(h, enemigoID, enemigo, ciudad.ID, unit.TypeWarrior, caso.guardia, 60)
		h.saquear(guerreroID, ciudad.ID)
		require.True(t, h.tickHasta(50, func() bool { return len(h.combat.pillages) > 0 }))
		_, responde := h.state.Engaged(enemigoID)
		assert.True(t, responde, "saqueador en %s, guardia en %s", caso.saqueador, caso.guardia)
	}
}

// RN-SCALE-007: esté en el hueco que esté, el castillo dispara a quien saquea su
// ciudad desde el lado contrario; al que ataca a su dueño tres tiles más allá del
// anillo por ese lado, a 9 de su hueco, no.
func TestElCastilloCubreElLadoContrarioDesdeCadaHueco(t *testing.T) {
	for _, ancla := range anclasDe(centroEnemigo) {
		signo := func(v int32) int32 { return max(min(v, 1), -1) }
		sx, sy := signo(centroEnemigo.X-ancla.X), signo(centroEnemigo.Y-ancla.Y)
		enfrente := world.Tile{X: centroEnemigo.X + 4*sx, Y: centroEnemigo.Y + 4*sy}
		h := newHarness(t)
		_, ciudad, g := conSaqueo(h, 500, enfrente)
		h.amurallar(ciudad)
		conCastillo(h, ciudad, castilloID, ancla)
		h.saquear(guerreroID, ciudad.ID)
		h.tick()
		objetivo, apunta := h.state.CastleTarget(castilloID)
		require.True(t, apunta, "castillo en %s, atacante en %s", ancla, enfrente)
		assert.Equal(t, guerreroID, objetivo)
		assert.Equal(t, int32(50), g.HP)

		lejos := world.Tile{X: enfrente.X + 3*sx, Y: enfrente.Y + 3*sy}
		h = newHarness(t)
		h.conectar()
		enemigo, ciudad := conEnemigo(h)
		h.amurallar(ciudad)
		conCastillo(h, ciudad, castilloID, ancla)
		g = ponerUnidad(h, guerreroID, h.playerID, h.cityID, unit.TypeWarrior, lejos, 60)
		ponerUnidad(h, enemigoID, enemigo, ciudad.ID, unit.TypeVillager, world.Tile{X: lejos.X + sx, Y: lejos.Y + sy}, 40)
		h.atacar(guerreroID, enemigoID)
		h.tick()
		require.Equal(t, unit.StatusAttacking, g.Status)
		_, apunta = h.state.CastleTarget(castilloID)
		assert.False(t, apunta, "castillo en %s, atacante en %s", ancla, lejos)
		assert.Equal(t, int32(60), g.HP)
	}
}

// RN-SCALE-005: el depósito es el primer tile transitable del anillo a 4 del
// centro, en el orden de siempre.
func TestElAldeanoNaceEnElAnilloNuevo(t *testing.T) {
	h := newHarness(t)
	h.amurallar(h.ciudad())
	h.state.World().SetBlocked(14, 10, 14, 10, true)
	h.darMadera(50)
	h.send(simulation.TrainUnit{PlayerID: h.playerID, RequestID: uuid.NewString(), CityID: h.cityID, Type: unit.TypeVillager})
	require.Empty(t, h.codigos())
	h.hasta(epoch + 20_200)
	require.Len(t, h.economy.births, 1)
	assert.Equal(t, world.Tile{X: 6, Y: 10}, h.economy.births[0].At, "tapado el este, el oeste")
}

// RN-ECON-015 con RN-SCALE-001: el bosque que quedó bajo el bloque urbano no
// cuenta al buscar otro tile. Bajo el bloque hay más tiles que intentos de
// pathfinding, todos más cerca que el único alcanzable: el aldeano lo encuentra.
func TestElBosqueBajoLaCiudadNoAgotaLaBusqueda(t *testing.T) {
	agotado, otro := world.Tile{X: 14, Y: 12}, world.Tile{X: 19, Y: 12}
	h := newHarnessConTerreno(t, func(terrain []byte) {
		for y := 7; y <= 13; y++ {
			for x := 11; x <= 13; x++ {
				terrain[y*64+x] = byte(world.Forest)
			}
		}
		terrain[int(agotado.Y)*64+int(agotado.X)] = byte(world.Forest)
		terrain[int(otro.Y)*64+int(otro.X)] = byte(world.Forest)
	})
	h.amurallar(h.ciudad())
	h.conectar()
	h.state.SetForest(agotado, deposit.State{Remaining: 10, RegrowsAtMs: lejos})
	h.recolectar(1, agotado)
	require.True(t, h.tickHasta(300, func() bool { return h.madera() == 10 }))
	tk, ok := h.state.Task(1)
	require.True(t, ok, "la tarea sigue")
	assert.Equal(t, otro, tk.Target)
}
