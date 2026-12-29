// Command scalereport dice qué ciudades en pie tendrían problema con el bloque
// urbano de 7 × 7 (SPEC-CITY-SCALE §4.6, Q5): las que se quedan sin ningún tile
// transitable en su anillo, las que pisan terreno intransitable o el borde del
// mundo y las que se solapan con una zona segura. Cuenta además las unidades
// que el arranque apartará de cada bloque.
//
//	go run ./cmd/scalereport
//
// Es de SÓLO LECTURA: no migra, no escribe y abre sus sesiones con
// default_transaction_read_only, así que PostgreSQL rechazaría una escritura.
// Sólo mira el centro de las ciudades, de modo que da lo mismo antes y después
// de la migración 000034; está pensado para correr antes.
//
// Lee EO_POSTGRES_URL, y EO_WORLD_SEED si está, como el servidor. Sale con 0 si
// no hay problemas, con 2 si alguna ciudad lo tiene y con 1 si no pudo mirar.
package main

import (
	"context"
	"errors"
	"fmt"
	"net/url"
	"os"
	"strconv"
	"time"

	"github.com/empires-online/empires-online/services/game-server/internal/config"
	"github.com/empires-online/empires-online/services/game-server/internal/domain/safezone"
	"github.com/empires-online/empires-online/services/game-server/internal/game/world"
	"github.com/empires-online/empires-online/services/game-server/internal/persistence/postgres"
)

func main() {
	_, _ = config.LoadDotEnv()
	problems, err := run()
	if err != nil {
		fmt.Fprintf(os.Stderr, "\n  ✗ %v\n\n", err)
		os.Exit(1)
	}
	if problems > 0 {
		os.Exit(2)
	}
}

func run() (int, error) {
	raw := os.Getenv("EO_POSTGRES_URL")
	if raw == "" {
		return 0, errors.New("EO_POSTGRES_URL es obligatoria")
	}
	dsn, err := readOnlyURL(raw)
	if err != nil {
		return 0, err
	}
	ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
	defer cancel()
	store, err := postgres.New(ctx, dsn)
	if err != nil {
		return 0, err
	}
	defer store.Close()

	state, err := postgres.NewWorldRepo(store).Load(ctx)
	if errors.Is(err, postgres.ErrNotFound) {
		return 0, errors.New("esta base no tiene mundo todavía: no hay nada que informar")
	}
	if err != nil {
		return 0, err
	}
	// La semilla con la que se generó el mundo es la guardada: el servidor usa
	// ésa. Otra en el entorno apunta a que la base no es la que se cree.
	if env := os.Getenv("EO_WORLD_SEED"); env != "" && env != strconv.FormatUint(state.Seed, 10) {
		return 0, fmt.Errorf("EO_WORLD_SEED=%s, pero el mundo de esta base se generó con la semilla %d", env, state.Seed)
	}
	w, err := world.New(state.Width, state.Height, state.ChunkSize, state.Seed,
		world.Generate(state.Width, state.Height, state.Seed))
	if err != nil {
		return 0, err
	}

	cities, err := postgres.NewCityRepo(store).ListAll(ctx)
	if err != nil {
		return 0, fmt.Errorf("leer ciudades: %w", err)
	}
	units, err := postgres.NewUnitRepo(store, state.ChunkSize).ListAlive(ctx)
	if err != nil {
		return 0, fmt.Errorf("leer unidades: %w", err)
	}
	zones, err := postgres.NewSafeZoneRepo(store).LoadAll(ctx)
	if err != nil {
		return 0, err
	}
	idx, _, err := safezone.BuildIndex(zones, w)
	if err != nil {
		return 0, err
	}

	fmt.Printf("\nLa ciudad a escala, mundo seed=%d %d×%d\n\n", state.Seed, state.Width, state.Height)
	return write(os.Stdout, inspect(w, cities, units, idx)), nil
}

// readOnlyURL añade a la URL el parámetro de sesión que deja de sólo lectura
// toda transacción de la conexión.
func readOnlyURL(raw string) (string, error) {
	u, err := url.Parse(raw)
	if err != nil || u.Scheme == "" {
		return "", errors.New("EO_POSTGRES_URL no es una URL de PostgreSQL válida")
	}
	q := u.Query()
	q.Set("default_transaction_read_only", "on")
	u.RawQuery = q.Encode()
	return u.String(), nil
}
