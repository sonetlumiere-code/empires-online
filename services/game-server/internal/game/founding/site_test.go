package founding

import (
	"context"
	"errors"
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/empires-online/empires-online/services/game-server/internal/game/world"
	"github.com/empires-online/empires-online/services/game-server/internal/pathfinding"
)

// mundoLiso devuelve un mundo de hierba salpicado de bosque —un tile FOREST en
// cada (4i+2, 4j+2), así que todo candidato tiene al menos dieciséis a 8 tiles
// o menos (RN-CITY-023, RN-ECON-017)— con los tiles indicados pintados encima.
func mundoLiso(t *testing.T, w, h int32, pintar map[world.Tile]world.TerrainType) *world.World {
	t.Helper()
	return mundoPintado(t, w, h, true, pintar)
}

// mundoPintado es mundoLiso con la retícula de bosque opcional.
func mundoPintado(t *testing.T, w, h int32, reticula bool, pintar map[world.Tile]world.TerrainType) *world.World {
	t.Helper()
	terrain := make([]byte, int(w)*int(h))
	for i := range terrain {
		terrain[i] = byte(world.Grassland)
		if x, y := int32(i)%w, int32(i)/w; reticula && x%4 == 2 && y%4 == 2 {
			terrain[i] = byte(world.Forest)
		}
	}
	for tile, tt := range pintar {
		terrain[int(tile.Y)*int(w)+int(tile.X)] = byte(tt)
	}
	mundo, err := world.New(w, h, 32, 1, terrain)
	require.NoError(t, err)
	return mundo
}

// bosqueDeLaSpec es el radio de RN-CITY-023, escrito como literal por la misma
// razón que separacionDeLaSpec.
const bosqueDeLaSpec int32 = 8

// tilesDeLaSpec es el umbral de RN-ECON-017, como literal.
const tilesDeLaSpec = 10

// hayBosqueCerca dice si hay al menos tilesDeLaSpec FOREST a bosqueDeLaSpec
// tiles o menos del centro, fuera de la zona urbana. Sólo la distancia: la
// alcanzabilidad la prueba TestUnBosqueAisladoPorAguaNoCuenta.
func hayBosqueCerca(w *world.World, c world.Tile) bool {
	n := 0
	for dy := -bosqueDeLaSpec; dy <= bosqueDeLaSpec; dy++ {
		for dx := -bosqueDeLaSpec; dx <= bosqueDeLaSpec; dx++ {
			if max32(abs32(dx), abs32(dy)) <= 3 || !w.InBounds(c.X+dx, c.Y+dy) {
				continue
			}
			if w.TerrainAt(c.X+dx, c.Y+dy) == world.Forest {
				n++
			}
		}
	}
	return n >= tilesDeLaSpec
}

// bosqueEn pinta un rectángulo de bosque.
func bosqueEn(pintar map[world.Tile]world.TerrainType, x0, y0, x1, y1 int32) {
	for y := y0; y <= y1; y++ {
		for x := x0; x <= x1; x++ {
			pintar[world.Tile{X: x, Y: y}] = world.Forest
		}
	}
}

// cuantosCerca cuenta los tiles de una lista a bosqueDeLaSpec o menos de c.
func cuantosCerca(c world.Tile, tiles []world.Tile) int {
	n := 0
	for _, t := range tiles {
		if chebyshev(c, t) <= bosqueDeLaSpec {
			n++
		}
	}
	return n
}

// semillaEn devuelve la semilla cuyo punto de partida es (x, y).
func semillaEn(w *world.World, x, y int32) uint64 {
	return uint64(y)*uint64(w.Width()) + uint64(x)
}

// verificarSitio comprueba las propiedades que INV-CITY-007 exige a un
// emplazamiento recién encontrado, ANTES de bloquear su zona urbana.
func verificarSitio(t *testing.T, w *world.World, s Site, villagers int) {
	t.Helper()
	c := s.Center
	require.True(t, w.InBounds(c.X, c.Y), "el centro %v cae fuera del mundo", c)
	for dy := -clearRadius; dy <= clearRadius; dy++ {
		for dx := -clearRadius; dx <= clearRadius; dx++ {
			assert.True(t, w.IsWalkable(c.X+dx, c.Y+dy),
				"el entorno de %v debe ser transitable y libre: falla (%d,%d)", c, c.X+dx, c.Y+dy)
		}
	}
	assert.Equal(t, world.RectAround(c, 3), s.Urban,
		"la zona urbana es exactamente el 7 × 7 alrededor del centro")
	require.Len(t, s.Spawns, villagers)
	for _, sp := range s.Spawns {
		assert.True(t, w.IsWalkable(sp.X, sp.Y), "el aldeano nace en %v, que no es transitable", sp)
		assert.Equal(t, spawnRadius, chebyshev(c, sp), "los aldeanos nacen justo fuera de la muralla")
	}
	assert.True(t, hayBosqueCerca(w, c), "RN-CITY-023: la ciudad de %v no tiene %d tiles de bosque a %d", c, tilesDeLaSpec, bosqueDeLaSpec)
}

// RN-CITY-023, el fallo visto en vivo el 2026-11-02: sobre el mundo canónico
// de 512 × 512, una de cada cinco ventanas del tamaño del área de interés no
// tiene ningún bosque, y la ciudad del smoke nació con el más cercano a 74
// tiles. Sin madera no hay casa ni aldeano. Con muchas semillas repartidas
// por el mapa, toda ciudad tiene que nacer con un bosque al lado.
func TestTodaCiudadNaceConUnBosqueCerca(t *testing.T) {
	const lado, semilla = 512, 20260909
	w, err := world.New(lado, lado, 32, semilla, world.Generate(lado, lado, semilla))
	require.NoError(t, err)

	for i := uint64(0); i < 64; i++ {
		s, err := FindSite(w, nil, i*4_099+17, 3, nil, Reach{})
		require.NoError(t, err, "semilla %d", i)
		verificarSitio(t, w, s, 3)
	}
}

// RN-CITY-023: un mundo sin un solo bosque no tiene emplazamiento: la ciudad no
// se funda donde no podría recolectar.
func TestSinBosqueNoHaySitio(t *testing.T) {
	w := mundoPintado(t, 64, 64, false, nil)
	_, err := FindSite(w, nil, semillaEn(w, 32, 32), 3, nil, Reach{})
	assert.True(t, errors.Is(err, ErrNoSite), "se esperaba ErrNoSite, llegó %v", err)
}

// RN-CITY-023: el bosque tiene que ser alcanzable a pie, no sólo estar cerca.
// Junto al punto de partida hay un bosque encerrado en agua; el único bosque
// alcanzable son doce tiles en (50..53, 50..52), así que la ciudad tiene que
// nacer cerca de ése.
func TestUnBosqueAisladoPorAguaNoCuenta(t *testing.T) {
	inicio := world.Tile{X: 20, Y: 20}
	isla := world.Tile{X: 27, Y: 20}
	pintar := map[world.Tile]world.TerrainType{isla: world.Forest}
	bosqueEn(pintar, 50, 50, 53, 52)
	// Nueve tiles más junto a la isla, también tras el agua: con ella serían
	// diez a mano si el agua no contara.
	bosqueEn(pintar, 29, 18, 31, 20)
	for y := int32(17); y <= 21; y++ {
		pintar[world.Tile{X: 28, Y: y}] = world.Water
		pintar[world.Tile{X: 32, Y: y}] = world.Water
	}
	for x := int32(28); x <= 32; x++ {
		pintar[world.Tile{X: x, Y: 17}] = world.Water
		pintar[world.Tile{X: x, Y: 21}] = world.Water
	}
	for dy := int32(-1); dy <= 1; dy++ {
		for dx := int32(-1); dx <= 1; dx++ {
			if dx != 0 || dy != 0 {
				pintar[world.Tile{X: isla.X + dx, Y: isla.Y + dy}] = world.Water
			}
		}
	}
	w := mundoPintado(t, 96, 96, false, pintar)

	s, err := FindSite(w, nil, semillaEn(w, inicio.X, inicio.Y), 3, nil, Reach{})
	require.NoError(t, err)
	verificarSitio(t, w, s, 3)
	var grupo []world.Tile
	for y := int32(50); y <= 52; y++ {
		for x := int32(50); x <= 53; x++ {
			grupo = append(grupo, world.Tile{X: x, Y: y})
		}
	}
	assert.GreaterOrEqual(t, cuantosCerca(s.Center, grupo), tilesDeLaSpec,
		"la ciudad de %v sólo tiene cerca el bosque aislado", s.Center)
}

// RN-ECON-017: hacen falta diez tiles con madera; nueve no bastan.
func TestNueveTilesDeBosqueNoBastan(t *testing.T) {
	pintar := map[world.Tile]world.TerrainType{}
	bosqueEn(pintar, 30, 30, 32, 32)
	w := mundoPintado(t, 64, 64, false, pintar)
	_, err := FindSite(w, nil, semillaEn(w, 32, 32), 3, nil, Reach{})
	assert.True(t, errors.Is(err, ErrNoSite), "se esperaba ErrNoSite, llegó %v", err)

	bosqueEn(pintar, 33, 30, 33, 30)
	w = mundoPintado(t, 64, 64, false, pintar)
	_, err = FindSite(w, nil, semillaEn(w, 32, 32), 3, nil, Reach{})
	require.NoError(t, err, "con el décimo tile sí hay sitio")
}

// RN-ECON-017: un bosque talado no cuenta. Junto al punto de partida hay doce
// tiles sin madera; la ciudad tiene que nacer junto al otro bosque.
func TestUnBosqueTaladoNoCuentaParaFundar(t *testing.T) {
	pintar := map[world.Tile]world.TerrainType{}
	bosqueEn(pintar, 22, 20, 25, 22)
	bosqueEn(pintar, 60, 60, 63, 62)
	w := mundoPintado(t, 96, 96, false, pintar)
	talado := func(tl world.Tile) bool { return !(tl.X >= 22 && tl.X <= 25 && tl.Y >= 20 && tl.Y <= 22) }

	s, err := FindSite(w, nil, semillaEn(w, 20, 20), 3, talado, Reach{})
	require.NoError(t, err)
	var otro []world.Tile
	for y := int32(60); y <= 62; y++ {
		for x := int32(60); x <= 63; x++ {
			otro = append(otro, world.Tile{X: x, Y: y})
		}
	}
	assert.GreaterOrEqual(t, cuantosCerca(s.Center, otro), tilesDeLaSpec,
		"la ciudad de %v nació junto al bosque talado", s.Center)

	sinCapa, err := FindSite(w, nil, semillaEn(w, 20, 20), 3, nil, Reach{})
	require.NoError(t, err)
	assert.Less(t, chebyshev(sinCapa.Center, world.Tile{X: 23, Y: 21}), chebyshev(s.Center, world.Tile{X: 23, Y: 21}),
		"control: sin la capa, el bosque de al lado sí cuenta")
}

// INV-CITY-007: sobre el generador real, el centro cae dentro del mundo y
// sobre terreno transitable, con todo su entorno despejado.
func TestElSitioCaeDentroDelMundoYSobreTerrenoTransitable(t *testing.T) {
	terrain := world.Generate(128, 128, 20260909)
	w, err := world.New(128, 128, 32, 20260909, terrain)
	require.NoError(t, err)

	for _, semilla := range []uint64{0, 1, 77, 4_096, 16_383, 1 << 40} {
		s, err := FindSite(w, nil, semilla, 3, nil, Reach{})
		require.NoError(t, err, "semilla %d", semilla)
		verificarSitio(t, w, s, 3)
	}
}

// INV-CITY-007: si no hay ningún emplazamiento válido, la fundación falla en
// lugar de colocar la ciudad donde sea.
func TestSinTerrenoTransitableNoHaySitio(t *testing.T) {
	agua := make(map[world.Tile]world.TerrainType, 32*32)
	for y := int32(0); y < 32; y++ {
		for x := int32(0); x < 32; x++ {
			agua[world.Tile{X: x, Y: y}] = world.Water
		}
	}
	w := mundoLiso(t, 32, 32, agua)

	_, err := FindSite(w, nil, 0, 3, nil, Reach{})
	assert.True(t, errors.Is(err, ErrNoSite), "se esperaba ErrNoSite, llegó %v", err)
}

// El entorno despejado no puede salirse del mundo: un candidato pegado al
// borde se descarta aunque la semilla apunte a él.
func TestUnCandidatoJuntoAlBordeSeDescarta(t *testing.T) {
	w := mundoLiso(t, 32, 32, nil)

	s, err := FindSite(w, nil, semillaEn(w, 0, 0), 3, nil, Reach{})
	require.NoError(t, err)
	verificarSitio(t, w, s, 3)
	assert.GreaterOrEqual(t, s.Center.X, clearRadius)
	assert.GreaterOrEqual(t, s.Center.Y, clearRadius)
}

// Un solo tile intransitable dentro del radio despejado descarta el
// candidato: la muralla y los aldeanos necesitan el entorno entero.
func TestUnObstaculoEnElEntornoDescartaElCandidato(t *testing.T) {
	inicio := world.Tile{X: 20, Y: 20}
	w := mundoLiso(t, 64, 64, map[world.Tile]world.TerrainType{
		{X: inicio.X + clearRadius, Y: inicio.Y}: world.Water,
	})

	s, err := FindSite(w, nil, semillaEn(w, inicio.X, inicio.Y), 3, nil, Reach{})
	require.NoError(t, err)
	assert.NotEqual(t, inicio, s.Center)
	verificarSitio(t, w, s, 3)
}

// separacionDeLaSpec es la distancia mínima entre centros que fija
// docs/invariants/city.md (INV-CITY-008). Se escribe aquí como literal y no se
// toma de minCityDistance: un test que compara la constante consigo misma no
// detecta que alguien la cambie.
const separacionDeLaSpec int32 = 24

// INV-CITY-008: fundar varias ciudades seguidas, bloqueando cada zona urbana
// como hace el servidor, deja los centros a 24 o más tiles Chebyshev y las
// zonas urbanas sin ningún tile en común.
func TestVariasFundacionesGuardanLaDistanciaYNoSeSolapan(t *testing.T) {
	terrain := world.Generate(256, 256, 20260909)
	w, err := world.New(256, 256, 32, 20260909, terrain)
	require.NoError(t, err)

	var fundados []Site
	var centros []world.Tile
	for i := 0; i < 12; i++ {
		// Semillas cercanas a propósito: todas empiezan a buscar en la misma
		// región, que es el caso en que la separación tiene que actuar.
		s, err := FindSite(w, centros, semillaEn(w, 128, 128)+uint64(i), 3, nil, Reach{})
		require.NoError(t, err, "fundación %d", i)
		verificarSitio(t, w, s, 3)
		w.SetBlocked(s.Urban.MinX, s.Urban.MinY, s.Urban.MaxX, s.Urban.MaxY, true)
		fundados = append(fundados, s)
		centros = append(centros, s.Center)
	}

	for i := range fundados {
		for j := i + 1; j < len(fundados); j++ {
			a, b := fundados[i], fundados[j]
			assert.GreaterOrEqual(t, chebyshev(a.Center, b.Center), separacionDeLaSpec,
				"ciudades %d y %d demasiado cerca", i, j)
			solapan := a.Urban.Intersects(b.Urban)
			assert.False(t, solapan, "las zonas urbanas %d y %d comparten tiles", i, j)
		}
	}
}

// La búsqueda es determinista: mismo mundo, mismas ciudades y misma semilla
// dan el mismo emplazamiento.
func TestLaBusquedaEsDeterminista(t *testing.T) {
	terrain := world.Generate(128, 128, 7)
	w, err := world.New(128, 128, 32, 7, terrain)
	require.NoError(t, err)
	existentes := []world.Tile{{X: 64, Y: 64}}

	a, err := FindSite(w, existentes, 12345, 3, nil, Reach{})
	require.NoError(t, err)
	b, err := FindSite(w, existentes, 12345, 3, nil, Reach{})
	require.NoError(t, err)
	assert.Equal(t, a, b)
}

func TestSinAldeanosNoSeFunda(t *testing.T) {
	w := mundoLiso(t, 32, 32, nil)
	_, err := FindSite(w, nil, 0, 0, nil, Reach{})
	assert.Error(t, err)
}

// FarEnough es la comprobación que el alta repite bajo el cerrojo: 23 tiles
// Chebyshev no bastan y 24 sí, en cualquier dirección.
func TestFarEnoughEsLaSeparacionDeLaSpec(t *testing.T) {
	centro := world.Tile{X: 100, Y: 100}
	for _, d := range []world.Tile{{X: 1, Y: 0}, {X: 0, Y: -1}, {X: 1, Y: 1}, {X: -1, Y: 1}} {
		cerca := world.Tile{X: centro.X + d.X*(separacionDeLaSpec-1), Y: centro.Y + d.Y*(separacionDeLaSpec-1)}
		lejos := world.Tile{X: centro.X + d.X*separacionDeLaSpec, Y: centro.Y + d.Y*separacionDeLaSpec}
		assert.False(t, FarEnough(centro, []world.Tile{cerca}), "a %v", cerca)
		assert.True(t, FarEnough(centro, []world.Tile{lejos}), "a %v", lejos)
	}
	assert.True(t, FarEnough(centro, nil), "sin ciudades, cualquier sitio vale")
}

// ─────────────────────────────────────────────────────────────
// El alcance de una caravana (SPEC-TRADE-REACH, RN-CITY-024,
// RN-CITY-025, INV-CITY-019)
// ─────────────────────────────────────────────────────────────

// vecindadDeLaSpec es EO_FOUNDING_MAX_NEIGHBOR_TILES por defecto (Q2), escrito
// como literal por la misma razón que separacionDeLaSpec.
const vecindadDeLaSpec int32 = 96

// alcanceDeLaSpec es la condición con los topes del canon: 96 tiles, y el A*
// de 50 000 nodos y 256 tiles (ADR-031).
func alcanceDeLaSpec() Reach {
	return Reach{MaxNeighborTiles: vecindadDeLaSpec, Pathfinder: pathfinding.NewAStar(50_000, 256),
		MaxNodes: 50_000, MaxDistance: 256}
}

// levantar bloquea la zona urbana de una ciudad existente, como la deja el alta.
func levantar(w *world.World, c world.Tile) {
	w.SetBlocked(c.X-3, c.Y-3, c.X+3, c.Y+3, true)
}

// columnaDe pinta de agua la columna x entera, salvo las filas de huecos.
func columnaDe(pintar map[world.Tile]world.TerrainType, x, alto int32, huecos ...int32) {
	for y := int32(0); y < alto; y++ {
		abierta := false
		for _, h := range huecos {
			abierta = abierta || y == h
		}
		if !abierta {
			pintar[world.Tile{X: x, Y: y}] = world.Water
		}
	}
}

// rutaEntre dice si la caravana de un sitio recién encontrado llega al
// depósito de una ciudad, con la zona urbana del sitio ya levantada.
func rutaEntre(t *testing.T, w *world.World, sitio, ciudad world.Tile, r Reach) bool {
	t.Helper()
	desde, ok := depositOf(w, sitio)
	require.True(t, ok)
	hasta, ok := depositOf(w, ciudad)
	require.True(t, ok)
	_, err := r.Pathfinder.FindPath(context.Background(), townGrid{World: w, center: sitio}, desde, hasta,
		pathfinding.Options{MaxNodes: r.MaxNodes, MaxDistance: r.MaxDistance})
	return err == nil
}

// RN-CITY-024 e INV-CITY-019: con una ciudad en el mundo, la espiral que antes
// fundaba a 160 tiles de ella funda ahora a 96 o menos, con ruta de caravana.
// Verificado por mutación (INV-CITY-019): sin la condición, el sitio cae a 160.
func TestUnaCiudadNuevaNaceAlAlcanceDeSuVecina(t *testing.T) {
	w := mundoLiso(t, 256, 256, nil)
	vecina := world.Tile{X: 40, Y: 40}
	levantar(w, vecina)
	existentes := []world.Tile{vecina}
	semilla := semillaEn(w, 200, 200)

	antes, err := FindSite(w, existentes, semilla, 3, nil, Reach{})
	require.NoError(t, err)
	require.Greater(t, chebyshev(antes.Center, vecina), vecindadDeLaSpec, "sin la regla, la ciudad nace lejos")

	s, err := FindSite(w, existentes, semilla, 3, nil, alcanceDeLaSpec())
	require.NoError(t, err)
	verificarSitio(t, w, s, 3)
	assert.LessOrEqual(t, chebyshev(s.Center, vecina), vecindadDeLaSpec)
	assert.GreaterOrEqual(t, chebyshev(s.Center, vecina), separacionDeLaSpec, "RN-CITY-004 sigue")
	assert.True(t, rutaEntre(t, w, s.Center, vecina, alcanceDeLaSpec()))
}

// RN-CITY-024: un lago de lado a lado separa la vecina del principio de la
// espiral, a 70 tiles. Esos candidatos están dentro de los 96, pero sin ruta:
// se saltan, y la ciudad nace en la orilla de la vecina.
func TestUnCandidatoSinRutaSeSalta(t *testing.T) {
	pintar := map[world.Tile]world.TerrainType{}
	columnaDe(pintar, 100, 256)
	w := mundoLiso(t, 256, 256, pintar)
	vecina := world.Tile{X: 60, Y: 60}
	levantar(w, vecina)
	semilla := semillaEn(w, 130, 60)

	antes, err := FindSite(w, []world.Tile{vecina}, semilla, 3, nil, Reach{})
	require.NoError(t, err)
	require.Greater(t, antes.Center.X, int32(100), "sin la regla, nace al otro lado del lago")

	s, err := FindSite(w, []world.Tile{vecina}, semilla, 3, nil, alcanceDeLaSpec())
	require.NoError(t, err)
	verificarSitio(t, w, s, 3)
	assert.Less(t, s.Center.X, int32(100), "nace en la orilla de la vecina")
	assert.LessOrEqual(t, chebyshev(s.Center, vecina), vecindadDeLaSpec)
	assert.True(t, rutaEntre(t, w, s.Center, vecina, alcanceDeLaSpec()))
}

// RN-CITY-024: la ruta es la de una caravana, con sus topes. Con un solo paso
// por el lago, en la fila 130, la otra orilla está en la misma componente que la
// vecina, pero la vuelta no cabe en 2 000 nodos: el tope corta el alcance y la
// ciudad nace en la orilla de la vecina. Con el tope de siempre, el paso sí
// cabe y vale la otra orilla.
func TestElTopeDelPathfindingCortaElAlcance(t *testing.T) {
	pintar := map[world.Tile]world.TerrainType{}
	columnaDe(pintar, 100, 256, 130)
	w := mundoLiso(t, 256, 256, pintar)
	vecina := world.Tile{X: 60, Y: 60}
	levantar(w, vecina)
	semilla := semillaEn(w, 130, 60)

	corto := alcanceDeLaSpec()
	corto.Pathfinder, corto.MaxNodes = pathfinding.NewAStar(2_000, 256), 2_000
	s, err := FindSite(w, []world.Tile{vecina}, semilla, 3, nil, corto)
	require.NoError(t, err)
	assert.Less(t, s.Center.X, int32(100), "sin ruta dentro del tope, la otra orilla no vale")

	largo, err := FindSite(w, []world.Tile{vecina}, semilla, 3, nil, alcanceDeLaSpec())
	require.NoError(t, err)
	assert.Greater(t, largo.Center.X, int32(100), "con 50 000 nodos, la vuelta por el paso cabe")
	assert.True(t, rutaEntre(t, w, largo.Center, vecina, alcanceDeLaSpec()))
}

// anotador es un pathfinder que apunta a qué depósito se le pidió ruta y
// responde que no la hay salvo para el depósito indicado.
type anotador struct {
	pedidos []world.Tile
	llega   *world.Tile
}

func (a *anotador) FindPath(_ context.Context, _ pathfinding.Grid, _, to world.Tile, _ pathfinding.Options) ([]world.Tile, error) {
	a.pedidos = append(a.pedidos, to)
	if a.llega != nil && *a.llega == to {
		return []world.Tile{to}, nil
	}
	return nil, pathfinding.ErrPathTooLong
}

// RN-CITY-025: las vecinas a 96 o menos se prueban de la más cercana a la más
// lejana y, a igual distancia, en el orden de existing (el de id); la que pasa
// de 96 no se prueba, y la primera con ruta basta.
func TestLasVecinasSePruebanDeLaMasCercanaYEmpatanPorId(t *testing.T) {
	w := mundoLiso(t, 256, 256, nil)
	candidato := world.Tile{X: 128, Y: 128}
	existentes := []world.Tile{
		{X: 128 + 60, Y: 128}, // 0: a 60
		{X: 128, Y: 128 - 30}, // 1: a 30
		{X: 128 + 97, Y: 128}, // 2: a 97, fuera de la vecindad
		{X: 128 - 30, Y: 128}, // 3: a 30, empata con 1 y va después
		{X: 128, Y: 128 + 96}, // 4: a 96 justos
	}
	for _, c := range existentes {
		levantar(w, c)
	}
	deposito := func(i int) world.Tile {
		d, ok := depositOf(w, existentes[i])
		require.True(t, ok)
		return d
	}

	pf := &anotador{}
	r := alcanceDeLaSpec()
	r.Pathfinder = pf
	assert.False(t, newReachCheck(w, existentes, r).ok(candidato))
	assert.Equal(t, []world.Tile{deposito(1), deposito(3), deposito(0), deposito(4)}, pf.pedidos)

	llega := deposito(3)
	pf = &anotador{llega: &llega}
	r.Pathfinder = pf
	assert.True(t, newReachCheck(w, existentes, r).ok(candidato))
	assert.Equal(t, []world.Tile{deposito(1), deposito(3)}, pf.pedidos, "basta una")
}

// RN-CITY-024: sin ninguna ciudad, la condición no se aplica y la primera nace
// como antes; tampoco se lanza ningún A*.
func TestElMundoVacioFundaComoAntes(t *testing.T) {
	w := mundoLiso(t, 128, 128, nil)
	pf := &anotador{}
	r := alcanceDeLaSpec()
	r.Pathfinder = pf
	antes, err := FindSite(w, nil, semillaEn(w, 64, 64), 3, nil, Reach{})
	require.NoError(t, err)
	s, err := FindSite(w, nil, semillaEn(w, 64, 64), 3, nil, r)
	require.NoError(t, err)
	assert.Equal(t, antes, s)
	assert.Empty(t, pf.pedidos)
}

// RN-CITY-024, Q3 y RN-CITY-006: la única ciudad está en una isla sin sitio
// para otra. Ningún candidato del mundo está a su alcance, así que la
// búsqueda se repite sin la condición y funda donde antes, sin ErrNoSite.
func TestUnaIslaSinSitioAlAlcanceFundaComoAntes(t *testing.T) {
	pintar := map[world.Tile]world.TerrainType{}
	// Isla de 13 × 13 en (34..46, 34..46), rodeada de agua de 4 tiles de ancho.
	for y := int32(30); y <= 50; y++ {
		for x := int32(30); x <= 50; x++ {
			if x < 34 || x > 46 || y < 34 || y > 46 {
				pintar[world.Tile{X: x, Y: y}] = world.Water
			}
		}
	}
	w := mundoLiso(t, 256, 256, pintar)
	isla := world.Tile{X: 40, Y: 40}
	levantar(w, isla)
	semilla := semillaEn(w, 200, 200)

	antes, err := FindSite(w, []world.Tile{isla}, semilla, 3, nil, Reach{})
	require.NoError(t, err)
	s, err := FindSite(w, []world.Tile{isla}, semilla, 3, nil, alcanceDeLaSpec())
	require.NoError(t, err, "el alta nunca falla por la regla de alcance")
	assert.Equal(t, antes, s)
}

// RN-CITY-005 con la regla: mismo mundo, mismas ciudades y misma semilla dan
// el mismo sitio, sobre el terreno generado.
func TestLaBusquedaConAlcanceEsDeterminista(t *testing.T) {
	w, err := world.New(256, 256, 32, 7, world.Generate(256, 256, 7))
	require.NoError(t, err)
	primera, err := FindSite(w, nil, 4242, 3, nil, alcanceDeLaSpec())
	require.NoError(t, err)
	levantar(w, primera.Center)
	existentes := []world.Tile{primera.Center}

	a, err := FindSite(w, existentes, 99_991, 3, nil, alcanceDeLaSpec())
	require.NoError(t, err)
	b, err := FindSite(w, existentes, 99_991, 3, nil, alcanceDeLaSpec())
	require.NoError(t, err)
	assert.Equal(t, a, b)
	assert.LessOrEqual(t, chebyshev(a.Center, primera.Center), vecindadDeLaSpec)
	assert.True(t, rutaEntre(t, w, a.Center, primera.Center, alcanceDeLaSpec()))
}

// El filtro de componentes es exacto: dos tiles que sólo se tocan en diagonal,
// con los dos flancos bloqueados, son de componentes distintas, y el A* (que
// no ataja esquinas) tampoco encuentra ruta entre ellos.
func TestLasComponentesSonLasDelPathfinder(t *testing.T) {
	pintar := map[world.Tile]world.TerrainType{}
	// Una pared de montaña en la diagonal x + y = 40, de un tile: sólo se cruza
	// atajando una esquina, de (x, 39 − x) a (x + 1, 40 − x).
	for x := int32(0); x <= 40; x++ {
		pintar[world.Tile{X: x, Y: 40 - x}] = world.Mountain
	}
	w := mundoPintado(t, 64, 64, false, pintar)
	labels := components(w)
	a, b := world.Tile{X: 10, Y: 10}, world.Tile{X: 40, Y: 40}
	la, lb := labels[int(a.Y)*64+int(a.X)], labels[int(b.Y)*64+int(b.X)]
	require.NotZero(t, la)
	require.NotZero(t, lb)
	assert.NotEqual(t, la, lb)
	_, err := pathfinding.NewAStar(50_000, 256).FindPath(context.Background(), w, a, b, pathfinding.Options{})
	assert.ErrorIs(t, err, pathfinding.ErrPathNotFound)
	assert.Equal(t, la, labels[int(39)*64+int(0)], "el mismo lado de la pared es una componente")
}

// RN-CITY-027 (SPEC-CITY-FALL): la ciudad nueva del vencido nace a 64 tiles o
// más de la caída y de la del vencedor, con el alcance de E30 si se puede; sin
// la distancia, la espiral que arranca en la propia caída volvería a ella.
func TestLaRefundacionNaceLejosDeLaCaidaYDelVencedor(t *testing.T) {
	w := mundoLiso(t, 256, 256, nil)
	caida, vencedor, tercera := world.Tile{X: 100, Y: 100}, world.Tile{X: 130, Y: 100}, world.Tile{X: 180, Y: 180}
	levantar(w, vencedor)
	levantar(w, tercera)
	enPie := []world.Tile{vencedor, tercera}
	semilla := semillaEn(w, caida.X, caida.Y)

	sinRegla, err := FindSite(w, enPie, semilla, 3, nil, alcanceDeLaSpec())
	require.NoError(t, err)
	require.Less(t, chebyshev(sinRegla.Center, caida), int32(64), "sin la distancia, vuelve junto a la caída")

	s, err := FindRefoundSite(w, enPie, []world.Tile{caida, vencedor}, 64, semilla, 3, nil, alcanceDeLaSpec())
	require.NoError(t, err)
	verificarSitio(t, w, s, 3)
	assert.GreaterOrEqual(t, chebyshev(s.Center, caida), int32(64))
	assert.GreaterOrEqual(t, chebyshev(s.Center, vencedor), int32(64))
	cerca := chebyshev(s.Center, vencedor) <= vecindadDeLaSpec || chebyshev(s.Center, tercera) <= vecindadDeLaSpec
	assert.True(t, cerca, "con el alcance de E30: nace a 96 o menos de una ciudad en pie")

	otra, err := FindRefoundSite(w, enPie, []world.Tile{caida, vencedor}, 64, semilla, 3, nil, alcanceDeLaSpec())
	require.NoError(t, err)
	assert.Equal(t, s, otra, "determinista (RN-CITY-005)")
}

// RN-CITY-027: si ningún sitio del mundo cumple la distancia, se funda donde la
// búsqueda de siempre: el vencido nunca se queda sin ciudad.
func TestSinSitioLejosLaRefundacionNaceComoUnAlta(t *testing.T) {
	w := mundoLiso(t, 64, 64, nil)
	caida := world.Tile{X: 32, Y: 32}
	s, err := FindRefoundSite(w, nil, []world.Tile{caida}, 64, semillaEn(w, 32, 32), 3, nil, Reach{})
	require.NoError(t, err)
	verificarSitio(t, w, s, 3)
	assert.Less(t, chebyshev(s.Center, caida), int32(64), "en un mundo de 64 × 64 no hay sitio a 64")
}

// SPEC-MULTI-CITY RN-CITY-030: el sitio de la segunda ciudad es el tile que eligió
// el jugador, con las reglas de siempre y sin espiral: un tile que no las cumple
// no se cambia por otro cercano.
func TestElSitioElegidoPasaLasReglasDeFundacionOSeRechaza(t *testing.T) {
	agua := map[world.Tile]world.TerrainType{{X: 41, Y: 40}: world.Water}
	w := mundoLiso(t, 96, 96, agua)
	capital := world.Tile{X: 10, Y: 10}

	s, err := CheckSite(w, world.Tile{X: 60, Y: 60}, []world.Tile{capital}, 2, nil)
	require.NoError(t, err)
	assert.Equal(t, world.Tile{X: 60, Y: 60}, s.Center)
	assert.Len(t, s.Spawns, 2)
	verificarSitio(t, w, s, 2)

	casos := map[string]world.Tile{
		"demasiado cerca de otra ciudad": {X: capital.X + 20, Y: capital.Y},
		"agua en el entorno":             {X: 40, Y: 40},
		"junto al borde":                 {X: 0, Y: 50},
		"fuera del mundo":                {X: 200, Y: 50},
	}
	for nombre, c := range casos {
		_, err := CheckSite(w, c, []world.Tile{capital}, 2, nil)
		assert.True(t, errors.Is(err, ErrNoSite), "%s: se esperaba ErrNoSite, llegó %v", nombre, err)
	}

	sinBosque := mundoPintado(t, 64, 64, false, nil)
	_, err = CheckSite(sinBosque, world.Tile{X: 32, Y: 32}, nil, 2, nil)
	assert.True(t, errors.Is(err, ErrNoSite), "sin bosque al alcance: %v", err)
}

// RN-SCALE-008, RN-CITY-003: un sitio pide despejados el bloque de 7 × 7 y su
// anillo, un 9 × 9: un tile de agua en cualquiera de esos 81 lo invalida, y uno
// justo fuera, no.
func TestFundarPideElBloqueYSuAnilloDespejados(t *testing.T) {
	centro := world.Tile{X: 32, Y: 32}
	for _, x := range world.RectAround(centro, 5).Tiles() {
		w := mundoLiso(t, 64, 64, map[world.Tile]world.TerrainType{x: world.Water})
		s, err := CheckSite(w, centro, nil, 3, nil)
		if chebyshev(centro, x) <= 4 {
			assert.ErrorIs(t, err, ErrNoSite, "agua en %s", x)
			continue
		}
		require.NoError(t, err, "agua en %s", x)
		assert.Equal(t, world.Rect{MinX: 29, MinY: 29, MaxX: 35, MaxY: 35}, s.Urban)
		assert.Equal(t, []world.Tile{{X: 36, Y: 32}, {X: 28, Y: 32}, {X: 32, Y: 36}}, s.Spawns)
	}
}
