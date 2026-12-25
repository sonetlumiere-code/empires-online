package building

import (
	"errors"
	"testing"

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/empires-online/empires-online/services/game-server/internal/domain/city"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/economy"
	"github.com/empires-online/empires-online/services/game-server/internal/game/world"
)

var dueno = uuid.MustParse("11111111-1111-4111-8111-111111111111")

func ciudad() *city.City {
	return &city.City{ID: 7, OwnerPlayerID: dueno, CenterX: 10, CenterY: 10, Era: city.EraStone, PopulationLimit: 20}
}

func madera(n int64) func(economy.Resource) *economy.Stock {
	return recursos(n, 0)
}

func recursos(madera, piedra int64) func(economy.Resource) *economy.Stock {
	m := map[economy.Resource]*economy.Stock{
		economy.ResourceWood:  {Resource: economy.ResourceWood, Amount: madera},
		economy.ResourceStone: {Resource: economy.ResourceStone, Amount: piedra},
	}
	return func(r economy.Resource) *economy.Stock { return m[r] }
}

// SPEC-ECON-WOOD §4.5: la casa cuesta 30, tarda 15 s y suma 5.
func TestLaCasaTieneLosValoresDelCatalogo(t *testing.T) {
	def, err := Lookup(TypeHouse)
	require.NoError(t, err)
	assert.Equal(t, economy.Costs{{Resource: economy.ResourceWood, Amount: 30}}, def.Costs)
	assert.Empty(t, def.RequiresEra)
	assert.False(t, def.UniquePerCity)
	assert.Equal(t, int64(15_000), def.BuildMs)
	assert.Equal(t, int32(5), def.PopulationBonus)

	_, err = Lookup("BARRACKS")
	assert.True(t, errors.Is(err, ErrUnknownType))
}

// RN-ECON-007, RN-SCALE-003: las ocho anclas de los huecos, y ningún otro tile,
// tampoco los demás de un hueco.
func TestSoloSeConstruyeEnElAnclaDeUnHueco(t *testing.T) {
	c := ciudad()
	huecos := 0
	for y := int32(5); y <= 15; y++ {
		for x := int32(5); x <= 15; x++ {
			err := CanPlace(c, world.Tile{X: x, Y: y}, nil)
			enEje := func(v int32) bool { return v == 8 || v == 10 || v == 12 }
			if enEje(x) && enEje(y) && (x != 10 || y != 10) {
				assert.NoError(t, err, "(%d,%d)", x, y)
				huecos++
				continue
			}
			assert.True(t, errors.Is(err, ErrInvalidSite), "(%d,%d): %v", x, y, err)
		}
	}
	assert.Equal(t, 8, huecos, "ocho huecos por ciudad bastan para el tope de STONE_AGE")
}

// INV-CITY-027: se encarga en todos los tiles donde CanPlace deja, uno detrás de
// otro; los edificios que quedan en pie no comparten ningún tile, no tocan el
// centro urbano y no se salen del bloque.
func TestDosEdificiosEnPieNoComparteNingunTile(t *testing.T) {
	c := ciudad()
	enPie := map[world.Tile]bool{}
	dueno := map[world.Tile]world.Tile{}
	for _, at := range world.RectAround(c.Center(), 6).Tiles() {
		if CanPlace(c, at, func(x world.Tile) bool { return enPie[x] }) != nil {
			continue
		}
		enPie[at] = true
		b := Building{Type: TypeHouse, X: at.X, Y: at.Y, Status: StatusComplete}
		for _, x := range b.Footprint(c).Tiles() {
			otro, repetido := dueno[x]
			assert.False(t, repetido, "%s es de los edificios de %s y %s", x, otro, at)
			assert.True(t, c.Occupies(x.X, x.Y), "%s se sale del bloque", x)
			assert.False(t, city.CenterRectAt(c.Center()).Contains(x), "%s es del centro urbano", x)
			dueno[x] = at
		}
	}
	assert.Len(t, enPie, 8)
	assert.Len(t, dueno, 49-9, "los ocho huecos cubren todo menos el centro")
}

// RN-SCALE-004: la huella de un edificio es su hueco, y la de la muralla, el
// bloque. Todos los huecos y la muralla están a 1 de algún tile del anillo.
func TestLaHuellaDeUnEdificioEsSuHueco(t *testing.T) {
	c := ciudad()
	lado := Building{Type: TypeHouse, X: 10, Y: 8}
	assert.Equal(t, world.Rect{MinX: 9, MinY: 7, MaxX: 11, MaxY: 8}, lado.Footprint(c))
	esquina := Building{Type: TypeCastle, X: 12, Y: 12}
	assert.Equal(t, world.Rect{MinX: 12, MinY: 12, MaxX: 13, MaxY: 13}, esquina.Footprint(c))
	muralla := Building{Type: TypeWall, X: 10, Y: 10}
	assert.Equal(t, world.Rect{MinX: 7, MinY: 7, MaxX: 13, MaxY: 13}, muralla.Footprint(c))
	fuera := Building{Type: TypeHouse, X: 11, Y: 10}
	assert.Equal(t, world.RectAround(fuera.Tile(), 0), fuera.Footprint(c), "una fila sin ancla ocupa su tile")
}

// RN-SCALE-007 (SPEC-CITY-SCALE Q9): desde cualquier hueco, el castillo alcanza a
// quien asedia su ciudad desde tres tiles, el alcance del arquero a caballo, por
// cualquier lado: todo lo que queda a tres tiles o menos del bloque. Con uno
// menos no llegaría al lado contrario.
func TestElCastilloAlcanzaAQuienAsediaDesdeTresPorCualquierLado(t *testing.T) {
	const alcanceDelArqueroACaballo = 3
	def, err := Lookup(TypeCastle)
	require.NoError(t, err)
	c := ciudad()
	for _, s := range c.Slots() {
		castillo := Building{Type: TypeCastle, X: s.Anchor.X, Y: s.Anchor.Y}
		lejos := int32(0)
		for _, x := range c.UrbanRect().Grow(alcanceDelArqueroACaballo).Tiles() {
			lejos = max(lejos, castillo.Footprint(c).DistanceTo(x))
		}
		assert.Equal(t, def.AttackRange, lejos, "castillo en %s", s.Anchor)
	}
}

func TestUnHuecoConEdificioNoAdmiteOtro(t *testing.T) {
	ocupado := world.Tile{X: 8, Y: 8}
	err := CanPlace(ciudad(), ocupado, func(t world.Tile) bool { return t == ocupado })
	assert.True(t, errors.Is(err, ErrInvalidSite))
	assert.NoError(t, CanPlace(ciudad(), world.Tile{X: 12, Y: 8}, func(t world.Tile) bool { return t == ocupado }))
}

// RN-ECON-007: el orden de las respuestas. La propiedad va primero y una
// ciudad ajena se responde igual que una que no existe.
func TestCanBuildRespondeEnOrden(t *testing.T) {
	hueco := world.Tile{X: 8, Y: 10}

	_, err := CanBuild(nil, dueno, TypeHouse, hueco, nil, nil, madera(100))
	assert.True(t, errors.Is(err, ErrCityNotFound))
	_, err = CanBuild(ciudad(), uuid.New(), TypeHouse, world.Tile{X: 0, Y: 0}, nil, nil, madera(0))
	assert.True(t, errors.Is(err, ErrCityNotFound), "ciudad ajena: ni el sitio ni la madera se miran")

	_, err = CanBuild(ciudad(), dueno, "TOWER", hueco, nil, nil, madera(100))
	assert.True(t, errors.Is(err, ErrUnknownType))

	_, err = CanBuild(ciudad(), dueno, TypeHouse, world.Tile{X: 10, Y: 10}, nil, nil, madera(0))
	assert.True(t, errors.Is(err, ErrInvalidSite), "el sitio antes que la madera")

	_, err = CanBuild(ciudad(), dueno, TypeHouse, hueco, nil, nil, madera(29))
	assert.True(t, errors.Is(err, economy.ErrInsufficientResources))

	def, err := CanBuild(ciudad(), dueno, TypeHouse, hueco, nil, nil, madera(30))
	require.NoError(t, err)
	assert.Equal(t, TypeHouse, def.Type)
}

// RN-ECON-009 e INV-ECON-004: el límite es la era más cinco por casa completa;
// las que están en obras no cuentan.
func TestElLimiteDePoblacionSumaCincoPorCasaCompleta(t *testing.T) {
	assert.Equal(t, int32(20), PopulationLimit(20, nil, 0))
	casas := []Building{
		{Type: TypeHouse, Status: StatusComplete},
		{Type: TypeHouse, Status: StatusUnderConstruction},
		{Type: TypeHouse, Status: StatusComplete},
	}
	assert.Equal(t, int32(30), PopulationLimit(20, casas, 0))
	assert.Equal(t, int32(10), PopulationBonus(casas))
}

// Completar dos veces no suma dos veces: el segundo intento es un error.
func TestUnaCasaSoloSeCompletaUnaVez(t *testing.T) {
	b := Building{ID: 1, Type: TypeHouse, Status: StatusUnderConstruction, CompletesAtMs: 1000}
	assert.False(t, b.Due(999))
	assert.True(t, b.Due(1000))
	require.NoError(t, b.Complete())
	assert.True(t, b.IsComplete())
	assert.False(t, b.Due(5000), "una casa completa no vuelve a vencer")
	assert.True(t, errors.Is(b.Complete(), ErrAlreadyDone))
}

func TestValidateRechazaFilasFueraDelCatalogo(t *testing.T) {
	assert.NoError(t, (&Building{Type: TypeHouse, Status: StatusComplete}).Validate())
	assert.NoError(t, (&Building{Type: TypeCastle, Status: StatusComplete}).Validate(), "desde E23")
	assert.Error(t, (&Building{Type: "TOWER", Status: StatusComplete}).Validate())
	assert.Error(t, (&Building{Type: TypeHouse, Status: "RUINED"}).Validate())
}

// SPEC-COMBAT-SIEGE §4.2: la casa tiene 150 de vida.
func TestLaCasaTieneVidaDeAsedio(t *testing.T) {
	def, err := Lookup(TypeHouse)
	require.NoError(t, err)
	assert.Equal(t, int32(150), def.MaxHP)
}

// RN-COMBAT-033 e INV-ECON-004: derribar dice si estaba completa (si su bono
// sale del límite), DESTROYED es terminal y una casa derribada no cuenta.
func TestDerribarUnaCasaEsTerminalYQuitaSuBono(t *testing.T) {
	completa := Building{ID: 1, Type: TypeHouse, Status: StatusComplete}
	enObra := Building{ID: 2, Type: TypeHouse, Status: StatusUnderConstruction, CompletesAtMs: 1000}

	era, err := completa.Destroy()
	require.NoError(t, err)
	assert.True(t, era, "estaba completa")
	era, err = enObra.Destroy()
	require.NoError(t, err)
	assert.False(t, era, "estaba en obras")

	for _, b := range []Building{completa, enObra} {
		assert.False(t, b.IsStanding())
		assert.False(t, b.Due(5000), "una casa derribada no vence")
		assert.True(t, errors.Is(b.Complete(), ErrAlreadyDone), "ni se completa")
		_, err := b.Destroy()
		assert.True(t, errors.Is(err, ErrInvalidBuilding), "ni se derriba dos veces")
	}
	assert.Equal(t, int32(20), PopulationLimit(20, []Building{completa, enObra}, 0))
	assert.NoError(t, (&Building{Type: TypeHouse, Status: StatusDestroyed}).Validate())
}

// SPEC-CIVILIZATION-GOODS Q6: el taller cuesta 100 de madera y 50 de piedra,
// tarda 45 s, no da población, aguanta 200, pide Bronce y es único.
func TestElTallerTieneLosValoresDelCatalogo(t *testing.T) {
	def, err := Lookup(TypeWorkshop)
	require.NoError(t, err)
	assert.Equal(t, economy.Costs{
		{Resource: economy.ResourceWood, Amount: 100},
		{Resource: economy.ResourceStone, Amount: 50},
	}, def.Costs)
	assert.Equal(t, int64(45_000), def.BuildMs)
	assert.Zero(t, def.PopulationBonus)
	assert.Equal(t, int32(200), def.MaxHP)
	assert.Equal(t, city.EraBronze, def.RequiresEra)
	assert.True(t, def.UniquePerCity)
}

// RN-GOODS-003: el taller pide Bronce y no admite otro en pie; después, el
// sitio y los dos recursos.
func TestElTallerPideBronceYEsUnico(t *testing.T) {
	hueco := world.Tile{X: 8, Y: 10}
	bronce := ciudad()
	bronce.Era = city.EraBronze
	ninguno := func(Type) bool { return false }
	uno := func(t Type) bool { return t == TypeWorkshop }

	_, err := CanBuild(ciudad(), dueno, TypeWorkshop, hueco, nil, ninguno, recursos(100, 50))
	assert.ErrorIs(t, err, ErrInvalidSite, "en Piedra no hay taller")
	_, err = CanBuild(bronce, dueno, TypeWorkshop, hueco, nil, uno, recursos(100, 50))
	assert.ErrorIs(t, err, ErrInvalidSite, "uno por ciudad")
	_, err = CanBuild(bronce, dueno, TypeWorkshop, hueco, nil, ninguno, recursos(100, 49))
	assert.ErrorIs(t, err, economy.ErrInsufficientResources)
	_, err = CanBuild(bronce, dueno, TypeHouse, world.Tile{X: 12, Y: 10}, nil, uno, recursos(30, 0))
	assert.NoError(t, err, "la casa no es única")

	def, err := CanBuild(bronce, dueno, TypeWorkshop, hueco, nil, ninguno, recursos(100, 50))
	require.NoError(t, err)
	assert.Equal(t, TypeWorkshop, def.Type)
}

// SPEC-CASTLE-AGE Q4 y Q5: el castillo cuesta 500 de madera y 800 de piedra,
// tarda 180 s, no da población, aguanta 1 000, pide Castillos, es único y es el
// único edificio que golpea: 10 cada 2 s a 5 tiles.
func TestElCastilloTieneLosValoresDelCatalogo(t *testing.T) {
	def, err := Lookup(TypeCastle)
	require.NoError(t, err)
	assert.Equal(t, economy.Costs{
		{Resource: economy.ResourceWood, Amount: 500},
		{Resource: economy.ResourceStone, Amount: 800},
	}, def.Costs)
	assert.Equal(t, int64(180_000), def.BuildMs)
	assert.Zero(t, def.PopulationBonus)
	assert.Equal(t, int32(1_000), def.MaxHP)
	assert.Equal(t, city.EraCastle, def.RequiresEra)
	assert.True(t, def.UniquePerCity)
	assert.True(t, def.CanShoot())
	assert.Equal(t, int32(10), def.AttackDamage)
	assert.Equal(t, int64(2_000), def.AttackIntervalMs)
	assert.Equal(t, int32(8), def.AttackRange, "SPEC-CITY-SCALE Q9")
	for _, t2 := range []Type{TypeHouse, TypeWorkshop} {
		d, err := Lookup(t2)
		require.NoError(t, err)
		assert.False(t, d.CanShoot(), "%s no golpea", t2)
	}
}

// RN-CASTLE-002 e INV-ECON-012: el castillo pide la Edad de los Castillos y no
// admite otro en pie; después, el sitio y los dos recursos.
func TestElCastilloPideCastillosYEsUnico(t *testing.T) {
	hueco := world.Tile{X: 8, Y: 10}
	ninguno := func(Type) bool { return false }
	uno := func(t Type) bool { return t == TypeCastle }
	en := func(e city.Era) *city.City {
		c := ciudad()
		c.Era = e
		return c
	}

	for _, e := range []city.Era{city.EraStone, city.EraBronze, city.EraIron} {
		_, err := CanBuild(en(e), dueno, TypeCastle, hueco, nil, ninguno, recursos(500, 800))
		assert.ErrorIs(t, err, ErrInvalidSite, "en %s no hay castillo", e)
	}
	_, err := CanBuild(en(city.EraCastle), dueno, TypeCastle, hueco, nil, uno, recursos(500, 800))
	assert.ErrorIs(t, err, ErrInvalidSite, "uno por ciudad")
	_, err = CanBuild(en(city.EraCastle), dueno, TypeCastle, hueco, nil, ninguno, recursos(500, 799))
	assert.ErrorIs(t, err, economy.ErrInsufficientResources)

	def, err := CanBuild(en(city.EraCastle), dueno, TypeCastle, hueco, nil, ninguno, recursos(500, 800))
	require.NoError(t, err)
	assert.Equal(t, TypeCastle, def.Type)
}

// SPEC-MARKETS Q3 y RN-MARKET-001: el mercado cuesta 150 de madera y 100 de
// piedra, tarda 60 s, no da población, aguanta 200, pide Bronce, es único y no
// golpea.
func TestElMercadoTieneLosValoresDelCatalogo(t *testing.T) {
	def, err := Lookup(TypeMarket)
	require.NoError(t, err)
	assert.Equal(t, economy.Costs{
		{Resource: economy.ResourceWood, Amount: 150},
		{Resource: economy.ResourceStone, Amount: 100},
	}, def.Costs)
	assert.Equal(t, int64(60_000), def.BuildMs)
	assert.Zero(t, def.PopulationBonus)
	assert.Equal(t, int32(200), def.MaxHP)
	assert.Equal(t, city.EraBronze, def.RequiresEra)
	assert.True(t, def.UniquePerCity)
	assert.False(t, def.CanShoot())
	assert.NoError(t, (&Building{Type: TypeMarket, Status: StatusComplete}).Validate())
}

// RN-MARKET-001: el mercado pide la Edad de Bronce y no admite otro en pie.
func TestElMercadoPideBronceYEsUnico(t *testing.T) {
	hueco := world.Tile{X: 8, Y: 10}
	ninguno := func(Type) bool { return false }
	uno := func(t Type) bool { return t == TypeMarket }
	en := func(e city.Era) *city.City {
		c := ciudad()
		c.Era = e
		return c
	}
	_, err := CanBuild(en(city.EraStone), dueno, TypeMarket, hueco, nil, ninguno, recursos(150, 100))
	assert.ErrorIs(t, err, ErrInvalidSite, "en la Edad de Piedra no hay mercado")
	_, err = CanBuild(en(city.EraBronze), dueno, TypeMarket, hueco, nil, uno, recursos(150, 100))
	assert.ErrorIs(t, err, ErrInvalidSite, "uno por ciudad")
	_, err = CanBuild(en(city.EraBronze), dueno, TypeMarket, hueco, nil, ninguno, recursos(150, 99))
	assert.ErrorIs(t, err, economy.ErrInsufficientResources)
	def, err := CanBuild(en(city.EraIron), dueno, TypeMarket, hueco, nil, ninguno, recursos(150, 100))
	require.NoError(t, err)
	assert.Equal(t, TypeMarket, def.Type)
}

// RN-SIEGE-001: la muralla, con los valores de SPEC-SIEGE-ENGINES §4.1.
func TestLaMurallaTieneLosValoresDelCatalogo(t *testing.T) {
	def, err := Lookup(TypeWall)
	require.NoError(t, err)
	assert.Equal(t, economy.Costs{
		{Resource: economy.ResourceWood, Amount: 100},
		{Resource: economy.ResourceStone, Amount: 200},
	}, def.Costs)
	assert.Equal(t, int64(120_000), def.BuildMs)
	assert.Zero(t, def.PopulationBonus)
	assert.Equal(t, int32(1_500), def.MaxHP)
	assert.Equal(t, city.EraBronze, def.RequiresEra)
	assert.True(t, def.UniquePerCity)
	assert.True(t, def.AtCenter)
	assert.False(t, def.CanShoot())
	assert.NoError(t, (&Building{Type: TypeWall, Status: StatusComplete}).Validate())
}

// RN-SIEGE-001: la muralla pide Bronce, es única y sólo va en el centro, el
// único tile de la zona urbana que ningún otro edificio admite.
func TestLaMurallaVaEnElCentroPideBronceYEsUnica(t *testing.T) {
	ninguno := func(Type) bool { return false }
	una := func(t Type) bool { return t == TypeWall }
	en := func(e city.Era) *city.City {
		c := ciudad()
		c.Era = e
		return c
	}
	centro := en(city.EraBronze).Center()
	_, err := CanBuild(en(city.EraStone), dueno, TypeWall, centro, nil, ninguno, recursos(100, 200))
	assert.ErrorIs(t, err, ErrInvalidSite, "en la Edad de Piedra no hay muralla")
	_, err = CanBuild(en(city.EraBronze), dueno, TypeWall, centro, nil, una, recursos(100, 200))
	assert.ErrorIs(t, err, ErrInvalidSite, "una por ciudad")
	_, err = CanBuild(en(city.EraBronze), dueno, TypeWall, world.Tile{X: centro.X + 1, Y: centro.Y}, nil, ninguno, recursos(100, 200))
	assert.ErrorIs(t, err, ErrInvalidSite, "fuera del centro")
	_, err = CanBuild(en(city.EraBronze), dueno, TypeWall, centro, nil, ninguno, recursos(100, 199))
	assert.ErrorIs(t, err, economy.ErrInsufficientResources)
	def, err := CanBuild(en(city.EraBronze), dueno, TypeWall, centro, nil, ninguno, recursos(100, 200))
	require.NoError(t, err)
	assert.Equal(t, TypeWall, def.Type)
	_, err = CanBuild(en(city.EraBronze), dueno, TypeHouse, centro, nil, ninguno, recursos(100, 200))
	assert.ErrorIs(t, err, ErrInvalidSite, "el centro sigue sin admitir otro edificio")
}

// El catálogo de tipos es el del esquema de la base y el de Zod, en orden.
func TestLosTiposDeEdificioEnOrden(t *testing.T) {
	assert.Equal(t, []Type{TypeHouse, TypeWorkshop, TypeCastle, TypeMarket, TypeWall}, Types())
	for _, tp := range Types() {
		_, err := Lookup(tp)
		assert.NoError(t, err, "%s", tp)
	}
}
