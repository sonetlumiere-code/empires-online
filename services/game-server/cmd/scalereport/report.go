package main

import (
	"fmt"
	"io"
	"strings"

	"github.com/empires-online/empires-online/services/game-server/internal/domain/city"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/safezone"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/unit"
	"github.com/empires-online/empires-online/services/game-server/internal/game/world"
)

// finding es lo que el informe dice de una ciudad.
type finding struct {
	City *city.City
	// NoRing: ningún tile del anillo de nacimiento y de depósito es transitable.
	NoRing bool
	// BadTiles son los tiles del bloque fuera del mundo o sobre terreno que no
	// se pisa.
	BadTiles int
	// SafeTiles son los tiles de una zona segura que caen en el bloque: el índice
	// los perdería (INV-SAFE-006).
	SafeTiles int
	// SafeRing son los tiles del anillo de nacimiento en una zona segura. No es un
	// problema del bloque, pero desde ellos no se ataca a la ciudad y quien nace
	// ahí queda oculto.
	SafeRing int
	// UnitsInside son las unidades en el mapa dentro del bloque: el arranque las
	// aparta (RN-CITY-022).
	UnitsInside int
}

// Problem dice si la ciudad es de las que decide la persona (SPEC-CITY-SCALE Q5).
func (f finding) Problem() bool { return f.NoRing || f.BadTiles > 0 || f.SafeTiles > 0 }

// inspect mira cada ciudad con la geometría del dominio, en el orden recibido.
// El mundo va sin ninguna zona urbana bloqueada. No toca nada.
func inspect(w *world.World, cities []*city.City, units []*unit.Unit, zones *safezone.Index) []finding {
	out := make([]finding, 0, len(cities))
	for _, c := range cities {
		f := finding{City: c}
		_, hasRing := c.FirstSpawnTile(w.IsWalkable)
		f.NoRing = !hasRing
		block := c.UrbanRect()
		for _, t := range block.Tiles() {
			if !w.InBounds(t.X, t.Y) || !w.IsWalkable(t.X, t.Y) {
				f.BadTiles++
			}
			if _, ok := zones.ZoneAt(t.X, t.Y); ok {
				f.SafeTiles++
			}
		}
		for _, t := range city.SpawnTilesAround(c.Center()) {
			if _, ok := zones.ZoneAt(t.X, t.Y); ok {
				f.SafeRing++
			}
		}
		for _, u := range units {
			if u.Status != unit.StatusGarrisoned && u.Status != unit.StatusDead && block.Contains(u.Tile()) {
				f.UnitsInside++
			}
		}
		out = append(out, f)
	}
	return out
}

// write imprime el informe y devuelve cuántas ciudades tienen un problema.
func write(out io.Writer, findings []finding) int {
	problems, units := 0, 0
	side := 2*city.UrbanRadius + 1
	for _, f := range findings {
		units += f.UnitsInside
		var notes []string
		if f.NoRing {
			notes = append(notes, fmt.Sprintf("ningún tile transitable en su anillo (a %d del centro)", city.SpawnRadius))
		}
		if f.BadTiles > 0 {
			notes = append(notes, fmt.Sprintf("%d tiles del bloque fuera del mundo o sobre terreno intransitable", f.BadTiles))
		}
		if f.SafeTiles > 0 {
			notes = append(notes, fmt.Sprintf("%d tiles del bloque en una zona segura", f.SafeTiles))
		}
		mark := "="
		if f.Problem() {
			mark = "✗"
			problems++
		}
		if f.SafeRing > 0 {
			notes = append(notes, fmt.Sprintf("aviso: %d de los 8 tiles de su anillo en una zona segura", f.SafeRing))
		}
		if f.UnitsInside > 0 {
			notes = append(notes, fmt.Sprintf("%d unidades dentro del bloque (el arranque las aparta)", f.UnitsInside))
		}
		if len(notes) == 0 {
			continue
		}
		_, _ = fmt.Fprintf(out, "  %s ciudad %d «%s» en (%d,%d): %s\n", mark, f.City.ID, f.City.Name,
			f.City.CenterX, f.City.CenterY, strings.Join(notes, "; "))
	}
	_, _ = fmt.Fprintf(out, "\n  %d ciudades en pie, %d con problema para el bloque de %d × %d; %d unidades dentro de un bloque.\n",
		len(findings), problems, side, side, units)
	return problems
}
