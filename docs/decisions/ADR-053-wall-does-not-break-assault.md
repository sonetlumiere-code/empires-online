# ADR-053: La muralla que se completa durante un asalto no lo rompe

Propósito: precisar [ADR-050](ADR-050-city-fall.md) §2, que hace que la ciudad que vuelve a estar amurallada rompa el
asalto en pie, por lo que midieron las dos ejecuciones largas de los bots ([SPEC-ASSAULT-BALANCE](../specs/assault-balance.md)).

| Campo | Valor |
|---|---|
| **Estado** | **Aceptado** |
| **Fecha** | **2026-11-28** |
| Ámbito | `internal/game/simulation` (`assaultBroken`), `internal/domain/cityfall` (`EndWalled`) |
| Índice | [README.md](README.md) |
| Relacionados | [ADR-050](ADR-050-city-fall.md) (el asalto durable y lo que lo rompe en cada tick), [ADR-048](ADR-048-siege-engines-and-wall.md) (la muralla en el tile del centro y `RN-SIEGE-006`) |

---

## Contexto

ADR-050 §2 fija que en cada tick, en la fase 5, el asalto vuelve a pasar el predicado de agresión, y que «la ciudad que
vuelve a estar amurallada (`State.Walled`) también lo rompe, por el mismo camino que `RN-SIEGE-006`». Las dos
ejecuciones largas a velocidad real (2026-11-25 y 2026-11-27, 6 h) dieron 4 caídas, todas donde no se rehízo la
muralla, y 0 de 7 estandartes contra un defensor en Castillos con piedra: encarga la muralla a los 30–80 ms de la
brecha, antes del estandarte, y se completa en 104 s, un octavo del plazo de 900 s. Ningún asalto se rompió por la
muerte del portaestandarte. Producto decidió el 2026-11-28 (Q1 de la spec) que la muralla rehecha no rompa el asalto
en pie y proteja del siguiente.

## Decisión

### 1. La muralla completa deja de ser una causa de fin

`assaultBroken` deja de mirar `State.Walled`. Un asalto en pie sigue hasta su plazo salvo por las demás causas de
ADR-050 §2: la unidad (muerta, con otra orden o fuera de su tile), el predicado de agresión (la paz, la protección del
asaltante) y la presencia del asaltante. `cityfall.EndWalled` deja de escribirse; el valor se conserva para leer los
asaltos ya terminados así.

### 2. Plantar sigue pidiendo la brecha

`RN-SIEGE-010` no cambia: `unit.assault` sobre una ciudad amurallada es `INVALID_TARGET`. La muralla completada durante
un asalto queda en pie con su vida entera: si el asalto se rompe por otra causa, impide el siguiente hasta que se
derribe; si la ciudad cae, se arrasa o pasa a la tomada como cualquier edificio completo ([ADR-052](ADR-052-city-taken.md)).

### 3. Nada que persistir ni que recuperar

El asalto ya es durable (`city_assaults`) y la muralla vive en la capa de edificios. Al arrancar, un asalto en pie con
la ciudad amurallada se carga y sigue: la recuperación sólo deja de romperlo.

## Consecuencias

- La contrajugada del defensor durante un asalto es matar al portaestandarte (sus guardias responden como a un golpe
  en su centro, `RN-SIEGE-011`); la muralla es la defensa de antes y de después.
- Los asaltos que hoy rompe la muralla rehecha pasan a llegar a su plazo o a romperse por la pelea: se esperan más
  caídas. La inmunidad de 72 h sigue impidiendo que el vencido caiga en bucle.
- `RN-SIEGE-006` no cambia: una ciudad que pasa a amurallada termina los asedios de edificios que la regla ya no
  admite, pero no el asalto.

## Alternativas consideradas

- **No dejar encargar la muralla con un asalto en pie.** No basta: el defensor la encarga antes de que se plante el
  estandarte.
- **Que la obra en brecha tarde el plazo del asalto.** Parecido en efecto, con un número más que equilibrar y que el
  cliente tendría que explicar.
- **Dejarlo como está** y dar más arietes a la partida de los bots: el equilibrio de las personas seguiría siendo «quien
  tiene piedra no cae».
