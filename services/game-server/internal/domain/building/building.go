// Package building modela los edificios de una ciudad.
//
// Cada uno ocupa un hueco de la zona urbana de su ciudad (SPEC-CITY-SCALE): no
// toca el pathfinding, porque esa zona ya es muralla en la capa de ocupación. Es
// dominio puro: decide si se puede construir y qué aporta, sin escribir ni
// conocer el protocolo.
//
// Spec: ../../../../../docs/specs/economy-wood.md §4.3.
package building

import (
	"errors"
	"fmt"

	"github.com/google/uuid"

	"github.com/empires-online/empires-online/services/game-server/internal/domain/city"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/economy"
	"github.com/empires-online/empires-online/services/game-server/internal/game/world"
)

// Type identifica un tipo de edificio del catálogo.
type Type string

// Tipos de edificio del catálogo.
const (
	// TypeHouse es la casa del primer slice (SPEC-ECON-WOOD).
	TypeHouse Type = "HOUSE"
	// TypeWorkshop es el taller, que elabora el bien de la civilización de su
	// dueño (SPEC-CIVILIZATION-GOODS §4.2).
	TypeWorkshop Type = "WORKSHOP"
	// TypeCastle es el castillo, que golpea a quien ataca a su dueño
	// (SPEC-CASTLE-AGE §4.2, ADR-044).
	TypeCastle Type = "CASTLE"
	// TypeMarket es el mercado, que deja publicar y comprar en el tablón
	// público (SPEC-MARKETS §4.1, ADR-047 §5).
	TypeMarket Type = "MARKET"
	// TypeWall es la muralla de piedra, que va en el tile del centro y protege
	// los edificios de la ciudad (SPEC-SIEGE-ENGINES §4.1, ADR-048 §1).
	TypeWall Type = "WALL"
)

// Status es el estado de un edificio.
type Status string

const (
	StatusUnderConstruction Status = "UNDER_CONSTRUCTION"
	StatusComplete          Status = "COMPLETE"
	// StatusDestroyed es una casa derribada por un asedio (SPEC-COMBAT-SIEGE).
	// Conserva su fila, no aporta y no se carga al arrancar (ADR-029 §6).
	StatusDestroyed Status = "DESTROYED"
)

// Valid indica si el estado pertenece al conjunto del esquema
// (buildings_status_valid).
func (s Status) Valid() bool {
	return s == StatusUnderConstruction || s == StatusComplete || s == StatusDestroyed
}

// Definition son las propiedades inmutables de un tipo de edificio.
type Definition struct {
	Type Type
	// Costs se debita en la transacción que inserta el edificio (RN-ECON-008),
	// en uno o varios recursos (ADR-036 §3).
	Costs economy.Costs
	// BuildMs es lo que tarda en completarse desde el encargo.
	BuildMs int64
	// PopulationBonus es lo que suma al population_limit de su ciudad una vez
	// completo (RN-ECON-009).
	PopulationBonus int32
	// MaxHP es su vida entera frente a un asedio (SPEC-COMBAT-SIEGE §4.2).
	MaxHP int32
	// RequiresEra es la era mínima de la ciudad; "" si no pide ninguna.
	RequiresEra city.Era
	// UniquePerCity: como mucho uno en pie por ciudad (INV-ECON-010,
	// INV-ECON-012).
	UniquePerCity bool
	// AtCenter: va en el tile del centro de la ciudad, sin ocupar hueco
	// (RN-SIEGE-001, ADR-048 §1).
	AtCenter bool
	// AttackDamage, AttackIntervalMs y AttackRange son su perfil de disparo,
	// si lo tiene (SPEC-CASTLE-AGE §4.3, ADR-044 §1): el daño de un golpe, el
	// intervalo entre golpes y el alcance en Chebyshev desde su hueco
	// (RN-SCALE-007).
	AttackDamage     int32
	AttackIntervalMs int64
	AttackRange      int32
}

// CanShoot indica si el tipo golpea a las unidades que atacan a su dueño
// (RN-CASTLE-004).
func (d Definition) CanShoot() bool {
	return d.AttackDamage > 0 && d.AttackIntervalMs > 0 && d.AttackRange > 0
}

// catalog vive en código, como el de unidades (SPEC-ECON-WOOD §4.5). Los
// valores son parámetros de equilibrio.
var catalog = map[Type]Definition{
	TypeHouse: {
		Type:            TypeHouse,
		Costs:           economy.Costs{{Resource: economy.ResourceWood, Amount: 30}},
		BuildMs:         15_000,
		PopulationBonus: 5,
		MaxHP:           150,
	},
	// SPEC-CIVILIZATION-GOODS Q6.
	TypeWorkshop: {
		Type: TypeWorkshop,
		Costs: economy.Costs{
			{Resource: economy.ResourceWood, Amount: 100},
			{Resource: economy.ResourceStone, Amount: 50},
		},
		BuildMs:       45_000,
		MaxHP:         200,
		RequiresEra:   city.EraBronze,
		UniquePerCity: true,
	},
	// SPEC-CASTLE-AGE Q4 y Q5: pide Castillos, es único, no da población,
	// aguanta 1 000 y golpea 10 cada 2 s. Su alcance es 8 desde E48
	// (SPEC-CITY-SCALE Q4 y Q9): lo justo para cubrir desde cualquier hueco a quien
	// asedia su ciudad desde tres tiles, el alcance del arquero a caballo, por el
	// lado contrario.
	TypeCastle: {
		Type: TypeCastle,
		Costs: economy.Costs{
			{Resource: economy.ResourceWood, Amount: 500},
			{Resource: economy.ResourceStone, Amount: 800},
		},
		BuildMs:          180_000,
		MaxHP:            1_000,
		RequiresEra:      city.EraCastle,
		UniquePerCity:    true,
		AttackDamage:     10,
		AttackIntervalMs: 2_000,
		AttackRange:      8,
	},
	// SPEC-MARKETS Q3: pide Bronce, es único, no da población y aguanta 200,
	// como el taller.
	TypeMarket: {
		Type: TypeMarket,
		Costs: economy.Costs{
			{Resource: economy.ResourceWood, Amount: 150},
			{Resource: economy.ResourceStone, Amount: 100},
		},
		BuildMs:       60_000,
		MaxHP:         200,
		RequiresEra:   city.EraBronze,
		UniquePerCity: true,
	},
	// SPEC-SIEGE-ENGINES Q3 y Q9: pide Bronce, es única, va en el centro, no da
	// población y aguanta 1 500.
	TypeWall: {
		Type: TypeWall,
		Costs: economy.Costs{
			{Resource: economy.ResourceWood, Amount: 100},
			{Resource: economy.ResourceStone, Amount: 200},
		},
		BuildMs:       120_000,
		MaxHP:         1_500,
		RequiresEra:   city.EraBronze,
		UniquePerCity: true,
		AtCenter:      true,
	},
}

// Types devuelve los tipos del catálogo en orden estable (el de su código).
func Types() []Type { return []Type{TypeHouse, TypeWorkshop, TypeCastle, TypeMarket, TypeWall} }

// Errores de dominio.
var (
	ErrUnknownType = errors.New("tipo de edificio desconocido")
	// ErrCityNotFound: la ciudad no existe o no es del jugador. Misma respuesta
	// en los dos casos, para no revelar ciudades ajenas (CITY_NOT_FOUND).
	ErrCityNotFound = errors.New("ciudad no encontrada")
	// ErrInvalidSite: el tile no admite el edificio (INVALID_TARGET).
	ErrInvalidSite     = errors.New("el tile no admite el edificio")
	ErrAlreadyDone     = errors.New("el edificio ya está completo")
	ErrInvalidBuilding = errors.New("edificio inválido")
)

// Lookup devuelve la definición de un tipo de edificio.
func Lookup(t Type) (Definition, error) {
	d, ok := catalog[t]
	if !ok {
		return Definition{}, fmt.Errorf("%w: %q", ErrUnknownType, t)
	}
	d.Costs = append(economy.Costs(nil), d.Costs...)
	return d, nil
}

// Building es un edificio del mundo.
type Building struct {
	ID     int64
	CityID int64
	Type   Type
	// X e Y son el ancla de su hueco (RN-SCALE-003); la muralla lleva el tile
	// del centro.
	X, Y          int32
	Status        Status
	CompletesAtMs int64
}

// Tile devuelve el ancla de su hueco, que es su identidad en el mapa: lo que
// ocupa lo dice Footprint.
func (b *Building) Tile() world.Tile { return world.Tile{X: b.X, Y: b.Y} }

// Footprint es su huella, a la que se mide toda distancia a él (RN-SCALE-004):
// su hueco entero, y para la muralla, que rodea la ciudad, el bloque urbano
// aunque su fila esté en el tile del centro. Una fila cuyo tile no es un ancla
// de la ciudad, que ningún encargo escribe (INV-CITY-027), ocupa sólo ese tile.
func (b *Building) Footprint(c *city.City) world.Rect {
	if b.Type == TypeWall {
		return c.UrbanRect()
	}
	if s, ok := c.SlotAt(b.Tile()); ok {
		return s.Rect
	}
	return world.RectAround(b.Tile(), 0)
}

// IsComplete indica si ya aporta su bono.
func (b *Building) IsComplete() bool { return b.Status == StatusComplete }

// Due indica si su construcción venció en `nowMs` y falta completarlo.
func (b *Building) Due(nowMs int64) bool {
	return b.Status == StatusUnderConstruction && b.CompletesAtMs <= nowMs
}

// Complete lo da por terminado. Un edificio completo no vuelve a completarse:
// es lo que impide sumar su bono dos veces (INV-ECON-004).
func (b *Building) Complete() error {
	if b.Status != StatusUnderConstruction {
		return fmt.Errorf("%w: edificio %d en %s", ErrAlreadyDone, b.ID, b.Status)
	}
	b.Status = StatusComplete
	return nil
}

// IsStanding indica si sigue en pie: en obra o completo.
func (b *Building) IsStanding() bool { return b.Status != StatusDestroyed }

// Destroy la derriba (SPEC-COMBAT-SIEGE RN-COMBAT-033) y dice si estaba
// completa, que es lo que decide si su bono sale del límite. DESTROYED es
// terminal: una casa derribada no vuelve a completarse ni se derriba dos veces.
func (b *Building) Destroy() (wasComplete bool, err error) {
	if b.Status == StatusDestroyed {
		return false, fmt.Errorf("%w: edificio %d ya derribado", ErrInvalidBuilding, b.ID)
	}
	wasComplete = b.Status == StatusComplete
	b.Status = StatusDestroyed
	return wasComplete, nil
}

// Validate comprueba una fila leída de la base contra el catálogo.
func (b *Building) Validate() error {
	if _, err := Lookup(b.Type); err != nil {
		return err
	}
	if !b.Status.Valid() {
		return fmt.Errorf("%w: estado %q", ErrInvalidBuilding, b.Status)
	}
	return nil
}

// CanPlace aplica la parte de RN-ECON-007 que depende del sitio: el tile es el
// ancla de uno de los ocho huecos de la ciudad y no tiene ya un edificio
// (RN-SCALE-003). Aceptar sólo anclas es lo que impide que dos edificios se
// pisen (INV-CITY-027). `occupied` dice si un ancla ya tiene edificio,
// confirmado o encargado.
func CanPlace(c *city.City, t world.Tile, occupied func(world.Tile) bool) error {
	if c == nil {
		return ErrCityNotFound
	}
	if !c.Occupies(t.X, t.Y) {
		return fmt.Errorf("%w: %s está fuera de la zona urbana", ErrInvalidSite, t)
	}
	if t == c.Center() {
		return fmt.Errorf("%w: el centro es del Centro Urbano", ErrInvalidSite)
	}
	if _, ok := c.SlotAt(t); !ok {
		return fmt.Errorf("%w: %s no es el ancla de un hueco", ErrInvalidSite, t)
	}
	if occupied != nil && occupied(t) {
		return fmt.Errorf("%w: %s ya tiene un edificio", ErrInvalidSite, t)
	}
	return nil
}

// CanBuild aplica RN-ECON-007 completa, en el orden en que responde: ciudad
// propia, tipo del catálogo, era y único por ciudad (RN-GOODS-003), sitio y
// recursos. Devuelve la definición, que lleva los costes y el tiempo.
// `standing` dice si la ciudad tiene ya en pie, o encargado, un edificio del
// tipo; `stock` da el stock de un recurso.
//
// La propiedad va primero: un jugador no puede deducir nada de una ciudad
// ajena por el error que recibe.
func CanBuild(
	c *city.City, requester uuid.UUID, t Type, tile world.Tile,
	occupied func(world.Tile) bool, standing func(Type) bool, stock func(economy.Resource) *economy.Stock,
) (Definition, error) {
	if c == nil || c.OwnerPlayerID != requester {
		return Definition{}, ErrCityNotFound
	}
	def, err := Lookup(t)
	if err != nil {
		return Definition{}, err
	}
	if def.RequiresEra != "" && !c.Era.AtLeast(def.RequiresEra) {
		return Definition{}, fmt.Errorf("%w: %s pide %s", ErrInvalidSite, t, def.RequiresEra)
	}
	if def.UniquePerCity && standing != nil && standing(t) {
		return Definition{}, fmt.Errorf("%w: la ciudad ya tiene %s", ErrInvalidSite, t)
	}
	if def.AtCenter {
		if tile != c.Center() {
			return Definition{}, fmt.Errorf("%w: %s va en el centro de la ciudad", ErrInvalidSite, t)
		}
	} else if err := CanPlace(c, tile, occupied); err != nil {
		return Definition{}, err
	}
	if stock == nil || !def.Costs.CanAfford(stock) {
		return Definition{}, economy.ErrInsufficientResources
	}
	return def, nil
}

// PopulationBonus es lo que suman al límite de población los edificios
// completos de la lista.
func PopulationBonus(bs []Building) int32 {
	var bonus int32
	for i := range bs {
		if !bs[i].IsComplete() {
			continue
		}
		if def, err := Lookup(bs[i].Type); err == nil {
			bonus += def.PopulationBonus
		}
	}
	return bonus
}

// PopulationLimit es RN-ECON-009 e INV-ECON-004: el population_cap de la era
// más el bono de los edificios completos y el de los territorios conquistados
// (SPEC-TERRITORY-CONQUEST §4.2, territory.ConqueredBonus). Es el único sitio
// donde se calcula.
func PopulationLimit(eraCap int32, bs []Building, territoryBonus int32) int32 {
	return eraCap + PopulationBonus(bs) + territoryBonus
}
