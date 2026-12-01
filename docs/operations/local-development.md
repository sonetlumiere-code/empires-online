# Entorno de desarrollo local

Guía reproducible para levantar Empires Online en una máquina de desarrollo: infraestructura en Docker, Game Server en Go, paquete de protocolo, migraciones y tests.

> Los comandos `pnpm run …` que aparecen aquí son **los scripts reales de `package.json`**
> (ver [Tabla de scripts](#8-tabla-de-scripts-pnpm)); no existe Makefile porque `make` **no está instalado**
> en la máquina de desarrollo Windows.
>
> `apps/web/` (el frontend Next.js) **ya existe** en el repositorio: Next.js 15 + React 19 + PixiJS 8,
> con sus tests de Vitest y `next build` correcto. `pnpm run web:dev` lo levanta en
> `http://localhost:3000`.

---

## 1. Hechos del entorno detectado

Lo siguiente son hechos verificados en esta máquina, no supuestos. Cualquier desviación debe corregirse antes de continuar. En una máquina nueva nada de esto está dado: §2.4 dice qué instalar y en qué orden seguir.

| Herramienta | Estado | Versión detectada | Acción |
|---|---|---|---|
| Windows 10 Pro | OK | 10.0.19045 | — |
| Node.js | OK | v22.17.1 | — |
| pnpm | OK | 10.25.0 | — |
| git | OK | 2.38.1 | — |
| Go | **OK, instalado** | 1.27.0 en `C:\Program Files\Go` | — (§2.1) |
| Docker CLI | OK | 20.10.22 | — |
| Docker Compose | OK | v2.15.1 (plugin `docker compose`) | — |
| Docker daemon | **NO SE USA** | — | Decisión, no limitación: esta máquina produce pantallazos azules por consumo de RAM y Docker consume demasiada. Tampoco llegó nunca a arrancar (servicio en *Manual*, exige elevación). El camino real es §3-bis |
| PostgreSQL 16 | **OK, instalado** | servicio `postgresql-x64-16` en el puerto 5432 | No se usa: su contraseña de superusuario se desconoce. §3-bis crea un cluster propio |
| `psql`, `initdb`, `pg_ctl` | **OK** | `C:\Program Files\PostgreSQL\16\bin` | Disponibles; no están en el `PATH` por defecto |
| WSL | **OK** | Ubuntu 22.04.1 LTS, **WSL 1** | Es el Linux donde corren `-race` y Redis (§3-bis.7) |
| gcc | **sólo en WSL** | 11.4.0 (ausente en Windows) | Sin él `-race` aborta con `-race requires cgo` |
| Go dentro de WSL | **OK** | 1.27.0 en `$HOME/golang` | Instalado por tarball; el `apt` de Ubuntu 22.04 trae 1.18 y `go.mod` exige 1.25.11 |
| Redis | **OK, en WSL** | 6.0.16 (la CI usa `redis:7-alpine`) | En Windows no hay; sin `EO_REDIS_URL` se usa estado caliente en proceso (§3-bis.2) |
| `make` | NO INSTALADO | — | No se usará: task runner = pnpm scripts |
| `gh` | **OK, instalado** | 2.100.0 (ámbito de usuario) | **Sin sesión iniciada**: `git push` usa Git Credential Manager, que es independiente |

Consecuencias directas, que conviene interiorizar antes de empezar:

- **El camino con Docker (§3 y §4) no es una opción en esta máquina.** No está ahí como alternativa
  equivalente sino como referencia para otros entornos. El camino real es §3-bis.
- **Los tests de integración de PostgreSQL se ejecutan y están en verde** por el camino de §3-bis, tanto
  desde Windows como desde WSL contra el mismo cluster. No se dan cifras aquí a propósito: cambian con
  cada milestone y la salida de `go test` es la única cuenta fiable.
- **Los tests de integración de Redis también** (§3-bis.7), ejecutados de verdad y no saltados.
  Los contratos de `internal/persistence/memory` siguen cubriendo lo mismo de forma determinista con un
  reloj falso, que es lo que permite trabajar sin arrancar WSL.
- **El detector de carreras pasa** sobre todos los paquetes con tests, desde WSL. Es lo que respalda la
  afirmación de que el bucle de juego está aislado por diseño y no necesita mutexes; en Windows no puede
  ejecutarse.
- **La CI se ejecuta.** El repositorio es público en
  [sonetlumiere-code/empires-online](https://github.com/sonetlumiere-code/empires-online) y Actions
  corre sobre cada push a `main`. Estuvo un tiempo bloqueada por facturación mientras el repositorio
  era privado: los jobs se rechazaban **antes de arrancar**, lo cual no era un fallo del código sino
  la ausencia de cualquier ejecución.
- **La construcción de la imagen del contenedor sólo se verifica en la CI**, porque no tiene sustituto
  local: construir una imagen exige un daemon y Docker está descartado en esta máquina. Ya no es una
  afirmación sin evidencia — el job la construye—, pero sigue siendo lo único del proyecto que nadie
  puede comprobar desde aquí.
- **No existe `make`.** Si un documento, script o hilo de CI referencia `make <target>`, es un error: el
  equivalente es `pnpm run <script>`.
- **Una carga pesada cada vez.** La misma restricción de memoria que descarta Docker se aplica a todo:
  nunca dos suites de Go a la vez —por ejemplo, una desde Windows y otra con `-race` desde WSL—, y nunca
  con el Game Server o `next dev` en marcha. Esa combinación tiró la máquina el 2026-10-07. Ejecuta las
  suites en serie y para los servidores en cuanto termines de usarlos.

---

## 2. Prerrequisitos

### 2.1 Go (ya instalado: 1.27.0)

El Game Server vive en `services/game-server` (módulo
`github.com/empires-online/empires-online/services/game-server`). La directiva `go` de su `go.mod` fija la
versión **mínima** del módulo — hoy `go 1.25.11` —; el toolchain instalado en esta máquina es **Go 1.27.0**,
que la satisface de sobra.

> **Divergencia detectada y corregida.** El workflow de CI fijaba `GO_VERSION: '1.23'`, por debajo de la
> directiva de `go.mod`, así que no habría compilado. La causa de fondo es que el mínimo no lo elige el
> proyecto: lo imponen las dependencias —`pgx/v5` y `prometheus/client_golang` declaran `go 1.25.0`—, y
> `go mod tidy` sube la directiva sola. Bajarla a mano no sirve: el siguiente `tidy` la vuelve a subir.
>
> La corrección es eliminar la duplicación, no ajustar los dos números. La CI ya no fija ninguna versión:
> usa `go-version-file: services/game-server/go.mod`, de modo que el único sitio donde vive el dato es
> `go.mod`. La imagen de `infra/docker/game-server.Dockerfile` se alineó a `golang:1.25-alpine`.

Se instaló con:

```powershell
winget install --id GoLang.Go
```

Tras la instalación hay que cerrar y reabrir la terminal para que `PATH` recoja `C:\Program Files\Go\bin`.
Verificación:

```powershell
go version
# observado: go version go1.27.0 windows/amd64
go env GOPATH GOMODCACHE
```

Si en una terminal nueva `go` no responde, el problema es el `PATH`, no la instalación. Si hiciera falta
reinstalar y `winget` no estuviera disponible, sirve el instalador MSI oficial de `https://go.dev/dl/`.

**Linux/macOS:**

```bash
# macOS (Homebrew)
brew install go
# Linux (tarball oficial)
curl -fsSLO https://go.dev/dl/go1.27.0.linux-amd64.tar.gz
sudo rm -rf /usr/local/go && sudo tar -C /usr/local -xzf go1.27.0.linux-amd64.tar.gz
export PATH=$PATH:/usr/local/go/bin
go version
```

**Todos los comandos de Go se ejecutan desde `services/game-server`**, porque ahí está el `go.mod`. Los
scripts de pnpm (`server:build`, `server:run`, `server:test`, `server:vet`, `server:fmt`) ya hacen ese `cd`
por ti; prefiérelos a invocar `go` a mano desde la raíz.

### 2.2 Node 22 y pnpm 10 (ya presentes)

```powershell
node --version    # v22.17.1
pnpm --version    # 10.25.0
```

Si `pnpm` no estuviera en el `PATH` de una terminal nueva, habilitarlo con Corepack:

```powershell
corepack enable
corepack prepare pnpm@10.25.0 --activate
```

### 2.3 Docker Desktop

Docker Desktop **está instalado** (CLI 20.10.22, Compose v2.15.1), pero en esta máquina **no se usa**:
produce pantallazos azules por consumo de RAM. Tampoco llegó a arrancar el daemon. No es un
prerrequisito pendiente: es una vía descartada. El camino que funciona aquí es §3-bis.

### 2.4 Máquina nueva: PostgreSQL 16 y, si hace falta, WSL

La tabla de §1 describe la máquina de referencia, donde ya estaban instalados. En una máquina limpia
faltan dos cosas que el resto de la guía da por hechas:

- **Los binarios de PostgreSQL 16.** `pnpm run pg:init` sólo necesita `initdb`, `pg_ctl` y `psql`; los
  busca en `C:\Program Files\PostgreSQL\<versión>` (la más alta) o en `EO_PG_BIN`:

  ```powershell
  winget install --id PostgreSQL.PostgreSQL.16
  ```

  El instalador registra además un servicio en el puerto 5432 con su propio superusuario. El proyecto no
  lo usa ni lo toca: el cluster propio de §3-bis vive en el 5433.
- **WSL con Ubuntu**, sólo si quieres Redis real o `-race` (§3-bis.7); sin él, el servidor usa estado
  caliente en proceso (§3-bis.2). Pide permisos de administrador y, a veces, un reinicio:

  ```powershell
  wsl --install -d Ubuntu
  ```

  Una instalación nueva crea la distro en **WSL 2**, no en WSL 1 como la máquina de referencia: el Game
  Server de Windows alcanza el Redis de WSL en `localhost:6379`, pero los tests lanzados *desde* WSL no
  alcanzan el PostgreSQL de Windows en `localhost:5433` (§3-bis.7, «Por qué `localhost:5433`…»).

Con eso, el orden es: §5.1 (clonar, instalar y `pnpm run protocol:build`) → §5.2 (`.env`) → `pnpm run pg:init` (§3-bis.1) →
§5.6 y §5.7 (servidor y web) → `pnpm run smoke` (§3-bis.9).

**En macOS** (verificado el 2026-11-02, Apple Silicon) no hay WSL ni `winget`: todo sale de Homebrew, sin
administrador y sin registrar servicios:

```bash
brew install go postgresql@16 redis
```

`postgresql@16` es *keg-only*: sus binarios quedan en `/opt/homebrew/opt/postgresql@16/bin`, fuera del
`PATH`. Si en el `PATH` hay otros (`libpq` trae `initdb` y `psql` de otra versión, pero no el servidor),
fija `EO_PG_BIN=/opt/homebrew/opt/postgresql@16/bin` en el `.env`. Redis se arranca a mano, en primer
plano, cuando hagan falta sus tests: `redis-server --port 6379`. Y si el puerto 5433 ya lo ocupa otra cosa
(`lsof -nP -iTCP:5433 -sTCP:LISTEN`), no la toques: pon `EO_PG_PORT` (§3-bis.1) y el mismo puerto en
`EO_POSTGRES_URL` y en `EO_TEST_POSTGRES_URL` de los tests de integración.

Dos diferencias más: el `sed -i` de macOS exige un argumento vacío (`sed -i '' ...`, §5.2), y sin
`LC_ALL` el postmaster aborta con «postmaster became multithreaded during startup»; `pg-local.mjs` ya
pone `LC_ALL=en_US.UTF-8` en macOS cuando la shell no trae ninguna.

---

## 3. Arrancar el daemon de Docker y comprobar que está vivo

> **Esta sección no aplica a la máquina de desarrollo actual.** Docker está descartado aquí (§1 y §2.3).
> Se conserva porque el `docker-compose.yml` y el `Dockerfile` del repositorio siguen siendo válidos en
> otros entornos y en la CI, y porque el diagnóstico de abajo es el correcto cuando alguien se encuentre
> el daemon apagado. Si estás trabajando en esta máquina, salta a **§3-bis**.

Este es el fallo número uno del entorno local. La CLI responde aunque el daemon esté apagado, así que
`docker --version` **no** es una comprobación válida.

### 3.1 Arrancar Docker Desktop (Windows)

```powershell
Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
```

Espera a que el icono de la bandeja quede en estado *Running*: en frío tarda 30–90 s, y durante ese rato
`docker info` sigue fallando. No es un error, es el arranque.

En Linux: `sudo systemctl start docker`. En macOS: abrir Docker Desktop desde Launchpad.

Para que no haya que repetirlo cada día, en Docker Desktop: *Settings → General → Start Docker Desktop when
you sign in to your computer*.

### 3.2 Comprobar que el daemon responde

La comprobación válida —la única— es:

```powershell
docker info
```

- Si responde con una sección `Server:` y datos del servidor (versión, número de contenedores,
  *Storage Driver*) → **daemon vivo**, puedes continuar.
- Si responde `error during connect: ... The system cannot find the file specified.` o
  `Cannot connect to the Docker daemon` → **daemon apagado**: vuelve a §3.1 y espera.

Comprobación abreviada, apta para un script o un hook previo a los tests:

```powershell
docker info --format '{{.ServerVersion}}'    # imprime la versión del servidor, o falla con código != 0
```

```bash
docker info >/dev/null 2>&1 && echo "daemon OK" || echo "daemon APAGADO"
```

Solo cuando `docker info` responda tiene sentido ejecutar `pnpm run db:up`.

---

## 3-bis. Camino alternativo: sin Docker y sin permisos de administrador

Docker no siempre está disponible, y en esta máquina fue justamente el caso: el servicio
`com.docker.service` está en *Manual* y arrancarlo exige elevación. Este camino evita Docker por
completo y **está verificado de extremo a extremo**: con él se aplicaron las migraciones por primera
vez, se ejecutaron los tests de integración y se jugó el vertical slice completo.

Necesita únicamente los binarios de PostgreSQL (`initdb`, `pg_ctl`, `createdb`) instalados. No
instala ningún servicio, no pide contraseñas ajenas y no toca ninguna otra instancia de PostgreSQL
que ya tengas.

### 3-bis.1 Un cluster propio de PostgreSQL

```bash
pnpm run pg:init
```

Crea un cluster en `.pgdata/` (ignorado por git), lo configura en el **puerto 5433** escuchando solo
en loopback, lo arranca y crea las bases `empires` y `empires_test`, y después el almacén de identidad de
`apps/web` (lo mismo que `pnpm run pg:identity`, abajo).

La clave de por qué esto resuelve el problema de credenciales: **quien ejecuta `initdb` es el
superusuario del cluster que crea**. No hay ninguna contraseña previa que averiguar. El rol se llama
`empires` y su contraseña es la que ya documenta `.env.example`.

| Comando | Efecto |
|---|---|
| `pnpm run pg:init` | Crea el cluster y las bases. Falla sin destruir nada si ya existe. |
| `pnpm run pg:start` / `pg:stop` | Arranca / detiene (`stop` usa modo `fast`: cierra conexiones y hace checkpoint). |
| `pnpm run pg:status` | Dice si está en marcha y en qué puerto. |
| `pnpm run pg:identity` | Crea, idempotente, el rol `empires_identity` y las bases `empires_identity` y `empires_identity_test` del almacén de identidad de `apps/web` ([ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)), y retira el `CONNECT` público de las cuatro bases. La contraseña del rol la **genera al azar** y la escribe, con las dos URL (`EO_IDENTITY_POSTGRES_URL`, `EO_TEST_IDENTITY_POSTGRES_URL`), sólo en el `.env` local: no está en ningún fichero versionado. Si el rol ya existe y el `.env` tiene su URL, no toca nada. En un cluster creado antes de ADR-018, ejecútalo una vez. |
| `pnpm run pg:psql` | Abre `psql` contra el cluster. Acepta argumentos: `pnpm run pg:psql -- -d empires_test -c "select 1"`. |
| `pnpm run pg:destroy` | **Borra el cluster entero.** Los datos no son fuente de nada: se recrean con `init`. |

> **`db:*` y `pg:*` no son sinónimos.** Los scripts `db:up`, `db:psql`, `db:redis`, `db:reset` y
> `db:logs` operan sobre **`docker compose`**, así que en una máquina sin Docker no funcionan ninguno.
> Los `pg:*` operan el cluster propio de esta sección. Las excepciones son `db:migrate` y `db:version`,
> que invocan el binario de Go y sirven en ambos caminos.

El script vive en [`scripts/pg-local.mjs`](../../scripts/pg-local.mjs). En Windows localiza los
binarios en `C:\Program Files\PostgreSQL\<versión>`; en Linux y macOS los espera en el `PATH`. Con
`EO_PG_BIN` se puede forzar la ruta. El puerto es el 5433 salvo que `EO_PG_PORT` diga otro; el script
lee las dos variables del entorno o, si no están, del `.env`. El puerto se escribe en el
`postgresql.conf` del cluster al hacer `init`: para cambiarlo después, `pg:destroy` y `pg:init`.

> Si prefieres usar un PostgreSQL que **ya administras** (y cuya contraseña de superusuario
> conoces), [`scripts/setup-local-db.sql`](../../scripts/setup-local-db.sql) crea en él el rol y las
> dos bases: `psql -U postgres -f scripts/setup-local-db.sql`. `psql` pedirá la contraseña de forma
> interactiva; no hay que escribirla en ningún archivo.

### 3-bis.2 Sin Redis: estado caliente en proceso

`EO_REDIS_URL` es **opcional en desarrollo**. Si se deja vacía, el servidor usa
`internal/persistence/memory` para las tres cosas que aporta Redis —presencia con expiración,
unicidad de tickets e idempotencia de comandos—, que son estado transitorio por definición
(ver [ADR-004](../decisions/ADR-004-redis-hot-state.md)).

Con **un solo proceso** las garantías son idénticas, y así lo verifican sus tests, que usan un reloj
falso y por tanto comprueban los TTL de forma instantánea y determinista.

Lo que NO da, y por eso la configuración lo **rechaza si `EO_ENV=production`**:

- No se comparte entre procesos: con dos instancias, un mismo ticket podría canjearse una vez en
  cada una y el anti-replay dejaría de serlo (`INV-SEC-003`).
- No sobrevive a un reinicio: al arrancar nadie está presente y todos los `requestId` vuelven a
  estar libres.

El servidor lo avisa en el arranque con un `WARN` deliberadamente ruidoso.

### 3-bis.3 El `.env` para este camino

```bash
EO_POSTGRES_URL=postgres://empires:empires_dev_password@localhost:5433/empires?sslmode=disable
EO_REDIS_URL=
```

El servidor **carga el `.env` por sí solo**: lo busca subiendo desde el directorio actual, así que
funciona igual desde la raíz del repositorio que desde `services/game-server`. Nunca pisa una
variable ya definida en el entorno —quien exporta algo a mano manda sobre el archivo— y su ausencia
no es un error, porque en producción no hay `.env`.

### 3-bis.4 Inspeccionar la base con pgAdmin

pgAdmin es un **cliente**, no un servidor: se conecta a un cluster ya existente y no cambia nada de
lo anterior. Suele venir incluido en el instalador oficial de PostgreSQL.

*Add New Server* → pestaña *Connection*:

| Campo | Valor |
|---|---|
| Host | `localhost` |
| Port | `5433` |
| Maintenance database | `empires` |
| Username | `empires` |
| Password | `empires_dev_password` |

Una advertencia al leer `units` desde pgAdmin: la columna `x`/`y` es la **posición consolidada**, no
necesariamente la actual. Mientras una unidad tiene un movimiento `ACTIVE`, su posición vigente se
deriva de la polilínea de `unit_movements` y solo se vuelca cada
`EO_PERSISTENCE_FLUSH_INTERVAL_TICKS`. No es un desfase accidental: es la estrategia descrita en
[persistence-strategy.md](../database/persistence-strategy.md).

### 3-bis.5 Aplicar el esquema

```bash
pnpm run db:migrate     # aplica las migraciones pendientes
pnpm run db:version     # muestra la versión aplicada y si el esquema quedó "dirty"
```

En desarrollo el servidor migra solo al arrancar (`EO_MIGRATE_ON_START`, por defecto activo fuera de
producción). En producción está desactivado a propósito: varias instancias levantándose a la vez
competirían por el mismo esquema, así que allí se ejecuta el binario `migrate` como paso previo del
despliegue. Ver [ADR-012](../decisions/ADR-012-database-migrations.md).

### 3-bis.6 Ejecutar los tests de integración por este camino

```bash
cd services/game-server
EO_INTEGRATION=1 \
EO_TEST_POSTGRES_URL="postgres://empires:empires_dev_password@localhost:5433/empires_test?sslmode=disable" \
go test -count=1 -tags=integration ./internal/persistence/postgres/...
```

Faltan aquí dos cosas: los tests de integración de **Redis** (`internal/persistence/redis`), que
necesitan un Redis real, y el **detector de carreras**, porque `-race` se apoya en cgo y aborta con
`-race requires cgo` si no hay un compilador de C en el `PATH` —el caso de Windows—. Ambas se
resuelven en §3-bis.7.

### 3-bis.7 Detector de carreras y Redis: desde WSL

Dos comprobaciones exigen Linux y no tienen equivalente en Windows: `-race`, que necesita un
compilador de C, y los tests de integración de Redis, que necesitan un Redis real. **WSL las cubre
sin Docker y sin permisos de administrador.** Es el camino verificado.

**Requisito:** una distribución instalada. `wsl -l -v` la lista.

**Paso 1 — compilador y Redis** (pide tu contraseña de la distro, no la de Windows):

```bash
wsl -d Ubuntu -- bash -c "sudo apt-get update && sudo apt-get install -y build-essential redis-server"
```

**Paso 2 — Go dentro de WSL.** El Go de Windows no sirve: son binarios de otro sistema operativo. Y
**no uses `apt install golang-go`**: Ubuntu 22.04 trae Go 1.18 y `go.mod` exige 1.25.11, así que
fallaría con un error sobre la directiva `go` que no sugiere en absoluto que el problema sea la
versión del paquete. El tarball oficial va a la carpeta personal y no necesita `sudo`:

```bash
wsl -d Ubuntu -- bash -lc 'cd "$HOME" && curl -sSL -o go.tgz https://go.dev/dl/go1.27.0.linux-amd64.tar.gz && mkdir -p golang && tar -C golang --strip-components=1 -xzf go.tgz && rm go.tgz && golang/bin/go version'
```

**Paso 3 — arrancar Redis.** Escucha en 6379 y no requiere privilegios; `--save ""` evita que escriba
volcados en disco, que para tests no aportan nada:

```bash
wsl -d Ubuntu -- bash -lc 'redis-server --daemonize yes --port 6379 --save "" --appendonly no; sleep 1; redis-cli ping'
```

**Paso 4 — la suite completa con `-race`,** que es exactamente lo que ejecuta el job `integration` de
la CI. Ajusta la ruta `/mnt/...` a donde tengas el repositorio:

```bash
wsl -d Ubuntu -- bash -lc 'export PATH="$HOME/golang/bin:$PATH"; cd /mnt/d/Desktop/dev/empires-online/services/game-server && EO_INTEGRATION=1 EO_TEST_POSTGRES_URL="postgres://empires:empires_dev_password@localhost:5433/empires_test?sslmode=disable" EO_TEST_REDIS_URL="redis://localhost:6379/1" go test -race -count=1 -tags=integration ./...'
```

**Por qué `localhost:5433` alcanza el PostgreSQL de Windows desde Linux:** porque la distro es
**WSL 1**, que comparte la pila de red con Windows. En **WSL 2** no es así —tiene su propio espacio
de red— y hay que apuntar a la IP del host de Windows, o activar el modo de red *mirrored* en
Windows 11. Comprueba cuál tienes con `wsl -l -v`: la columna `VERSION` lo dice. Confundir las dos
produce un `connection refused` que parece un problema de PostgreSQL y no lo es.

**Nota de versión:** aquí Redis es el que traiga la distro (6.0.16 en Ubuntu 22.04) y la CI usa
`redis:7-alpine`. Los comandos que ejercen estos tests son muy anteriores a ambas versiones, pero la
diferencia existe.

**Para usar ese Redis también en el servidor**, y no sólo en los tests, pon en el `.env`:

```
EO_REDIS_URL=redis://localhost:6379/0
```

Con eso el arranque registra `"msg":"estado caliente en Redis"` en lugar del aviso de estado en proceso.
Se puede confirmar que la rama está viva mirando las claves que escribe —presencia con TTL, `jti` de
tickets consumidos e idempotencia de comandos, que son los tres usos que ADR-004 le asigna—:

```bash
wsl -d Ubuntu -e bash -lc 'for k in $(redis-cli -n 0 --scan); do echo "$k ttl=$(redis-cli -n 0 ttl $k)"; done'
```

### 3-bis.8 Sembrar un mundo de desarrollo

Un mundo recién creado no tiene jugadores ni safe zones. Para probar a mano —por ejemplo, ver cómo
una unidad se oculta para un jugador y no para su dueño— hace falta poblarlo:

```bash
# 1. El servidor tiene que haber arrancado una vez: es él quien crea el mundo y los territorios.
# 2. Y tiene que estar PARADO al sembrar: el mundo vive en su RAM.
pnpm run dev:seed
# 3. Arrancarlo otra vez para que cargue lo sembrado.
pnpm run server:run
```

Crea cuatro jugadores —`dev_norte`, `dev_sur`, `dev_este` y `dev_oeste`— por el mismo camino que la
fundación, y una zona `DENSE_FOREST` junto a cada ciudad; después, `apps/web/scripts/seed-identity.mjs` crea
sus cuentas en el almacén de identidad, ya activas, con la contraseña `semilla-de-desarrollo`. Los dos lados
casan por el id: cada jugador de desarrollo lleva un UUID v5 de su nombre (`devseed.PlayerID`), que el script
de identidad calcula igual. Un `dev_*` sembrado antes de ADR-018 tiene un id aleatorio y su cuenta no lo
encontraría: la siembra lo avisa, y la salida es recrear la base de desarrollo y volver a sembrar. Las ciudades nacen juntas, a la separación mínima, así que cada jugador ve a los demás. Es
idempotente: volver a ejecutarlo no duplica nada.

Se niega a ejecutarse si `EO_ENV` no es `development`, si el servidor está escuchando en
`EO_HTTP_ADDR` o si la base no tiene mundo todavía. Escribe sólo en la base de `EO_POSTGRES_URL`:
**no forma parte del mundo canónico**, cuyas zonas son una decisión de diseño pendiente
([../specs/safe-zones.md](../specs/safe-zones.md) §2).

Con `EO_DEVSEED_STOCK_FOR=usuario[,usuario…]` sube además el almacén de la ciudad de cada uno hasta el coste del
avance a la Edad de Bronce (400 de madera y 200 de piedra, leídos del catálogo de `internal/domain/advance`), sólo
hacia arriba. Sirve para probar `city.advance` en vivo sin una sesión de recolección: la colina más cercana a las
ciudades de desarrollo está a 160 tiles o más ([../specs/economy-stone.md](../specs/economy-stone.md) §4.1).

```bash
EO_DEVSEED_STOCK_FOR=smoke_runner,smoke_victim pnpm run dev:seed
```

No siembra ninguna `CAVERN`, y no es un fallo de la siembra: el mundo de la semilla canónica tiene
24 tiles de montaña en 512 × 512, y ninguno cerca de estas ciudades. Ver `Q-17` en
[../roadmap/backlog.md](../roadmap/backlog.md).

### 3-bis.9 Comprobar el montaje de extremo a extremo

Con el servidor **y la web** arrancados (`pnpm run server:run` y `pnpm run web:dev`), esto recorre el vertical
slice completo y dice si la máquina quedó bien montada:

```bash
pnpm run smoke
```

Es la misma comprobación que cierra un despliegue ([deployment.md](./deployment.md) §6, Paso 5). Verifica
`/health` y `/ready`, da de alta un jugador **a través de Next.js** (o entra con él, si ya existe), hace el handshake, recibe el snapshot, ordena un movimiento y
**cierra la conexión a mitad de trayecto para reconectar después —con un ticket pedido con la cookie de sesión— y
comprobar que la unidad llegó igualmente**. `--url` apunta al Game Server y `--web` a Next.js.
Falla con código distinto de cero y explica en qué paso. Con `--piedra`
([../specs/economy-stone.md](../specs/economy-stone.md)) busca la colina más cercana a la ciudad moviendo la vista en
anillos, porque las de desarrollo quedan fuera del área de interés, manda un aldeano a recoger piedra y espera la
primera carga (`hill.update` y la carga con `carryingResource: STONE`) y su depósito: unos minutos. Con `--avance`
encarga el avance a la Edad de Bronce (necesita el almacén que siembra `EO_DEVSEED_STOCK_FOR`), comprueba que la
ciudad no entrena mientras dura y espera los 90 s hasta la era nueva; es irreversible para esa ciudad. Con `--incursion` añade el combate
([../specs/combat-raid.md](../specs/combat-raid.md)): junta 60 de madera, entrena un guerrero, acerca un aldeano
de un segundo jugador (`smoke_victim`) y lo mata. Tarda minutos y mata una unidad de otra cuenta, así que no
corre por defecto ni tras un despliegue en producción. Con `--saqueo` ([../specs/combat-pillage.md](../specs/combat-pillage.md)), un
guerrero propio va hasta la muralla de `smoke_victim`, que se conecta para no estar protegida (y, si le falta,
junta madera trayendo a casa a sus aldeanos), y la saquea: comprueba el golpe, el aviso `pillagedAtMs` a la
víctima y la carga del guerrero. También tarda minutos y roba madera de otra cuenta. Con `--asedio`
([../specs/combat-siege.md](../specs/combat-siege.md)), `smoke_victim` se conecta y, si no tiene una casa completa, junta 30
de madera y la construye; un guerrero propio la golpea hasta derribarla: comprueba la vida que baja, el aviso
`besiegedAtMs`, `building.destroyed` y el límite de población de la víctima 5 más bajo. Tarda minutos y derriba una
casa de otra cuenta. Con `--diplomacia`
([../specs/diplomacy.md](../specs/diplomacy.md)), `smoke_runner` y `smoke_victim` firman un pacto de no agresión (o
reutilizan el vigente), se comprueba que el pacto impide el saqueo y `smoke_runner` lo rompe: el tratado queda en
preaviso 15 minutos. Repetirlo antes falla y dice cuánto falta. Con `--comercio`
([../specs/trade.md](../specs/trade.md)), `smoke_runner` y `smoke_victim` usan el tratado vigente entre los dos (también en
preaviso) o firman uno `TRADE`; se comprueba que ofrecer más madera de la que hay se rechaza con `INSUFFICIENT_RESOURCES`,
`smoke_runner` ofrece 50 de madera por 10 de piedra, los dos ven la oferta desde su lado, `smoke_victim` la acepta, su
almacén cambia en el acto y el registro de `smoke_runner` cuenta el trato con sus cantidades. `smoke_victim` necesita
10 de piedra: con el servidor parado, `EO_DEVSEED_STOCK_FOR=smoke_victim pnpm run dev:seed`. Con `--registro`
([../specs/event-log.md](../specs/event-log.md)), `smoke_victim` se conecta y su registro tiene que nombrar a
`smoke_runner` (el saqueo con `--saqueo`, la casa con `--asedio`, la ruptura con `--diplomacia`), `smoke_runner` ve su lado, y la víctima da
por visto lo asentado, reconecta con un ticket nuevo y el cursor sigue marcado. Necesita que antes haya pasado algo
entre los dos, en la misma pasada o en una anterior, y espera hasta 26 s a que lo más reciente se asiente. En una
misma pasada el orden es saqueo, asedio, diplomacia, comercio y registro: el pacto de `--diplomacia` impediría el asedio durante
sus 15 minutos de preaviso.

---

### 3-bis.10 Poblar el mundo con bots

Con el Game Server y la web en marcha (§3-bis.9), `pnpm run bots` da de alta (o entra con) unas cuentas `bot_*` y las
pone a jugar por el WebSocket como un cliente más ([SPEC-BOTS](../specs/bots.md), [ADR-049](../decisions/ADR-049-bots-as-protocol-clients.md)):
recolectan, construyen, entrenan, avanzan de era y, los saqueadores, saquean y asedian a otros bots. Necesita
`EO_BOT_PASSWORD` en el `.env` (ver `.env.example`).

```bash
pnpm run bots -- --web http://localhost:3001 --constructores 3 --saqueadores 1 --duracion 30m --semilla 42
```

- Las cuentas se numeran por perfil (`bot_constructor_1`, `bot_saqueador_1`…) y se reutilizan entre ejecuciones: una
  segunda ejecución sigue las mismas partidas. Hasta 20 bots por proceso.
- Sin `--contra-humanos`, un saqueador sólo elige como blanco ciudades de bots: se puede jugar con una cuenta propia
  mientras corren.
- Desde E29 ([SPEC-BOTS-TRADE](../specs/bots-trade.md)) los bots firman tratados `TRADE` entre sí (y pacto entre
  constructores), cierran tratos y el constructor usa el mercado. `--sin-comercio` lo apaga, para comparar con una
  ejecución de E28. Con `--con-humanos` aceptan también los tratados `TRADE` y los tratos de una cuenta propia: para
  probar el comercio con un bot desde el HUD (proponle un acuerdo comercial y luego un trato de bien por bien).
- `--sufijo a1` da cuentas nuevas (`bot_constructor_1_a1`…) para medir una partida desde cero sin tocar las de
  siempre; con otro sufijo, otras cuentas.
- Desde E30 ([SPEC-TRADE-REACH](../specs/trade-reach.md)) un bot sólo comercia con los bots de su misma ejecución y
  aparta para el resto de la ejecución al que no tiene ruta de caravana hasta él: el registro lo apunta una vez
  (`trade` con `status: "unreachable"`) y no le vuelve a proponer. Lanza juntos los bots que tienen que comerciar.
  Las cuentas nuevas nacen al alcance de una caravana de alguna ciudad, pero no necesariamente de las de sus
  compañeros de ejecución.
- La partida del saqueador se reúne a 16 tiles del blanco antes de saquear; el resumen dice cuántos se reunieron y
  cuánto esperaron, y el balance de cada partida.
- Desde E32 ([SPEC-BOTS-ASSAULT](../specs/bots-assault.md)) el saqueador, en Hierro, entrena 2 arietes y sale a
  asaltar con 4 militares una ciudad de otro bot de su ejecución, de Bronce o posterior y fuera de su inmunidad de
  72 h: abre la muralla con los arietes, planta el estandarte y escolta hasta la caída. El bot cuya ciudad cae sigue
  jugando desde la refundada. Para verlo en una prueba corta: el servidor con `EO_CITY_ASSAULT_SECONDS=120` y
  `EO_CITY_FALL_IMMUNITY_HOURS=0`, y el saqueador sembrado hasta Hierro con el servidor parado
  (`EO_DEVSEED_STOCK_FOR=bot_saqueador_1 pnpm run dev:seed` siembra lo del avance siguiente; el bot avanza solo, y se
  repite por cada era). El registro apunta `assault`, `fell` y
  `wall`, y el resumen, las caídas por hora y la recuperación del vencido. Entre una ejecución y la siguiente: un
  asalto plantado sigue en el servidor y puede tumbar la ciudad al empezar la siguiente, y los militares que una
  partida cortada deja fuera de la vista de casa no los recupera el proceso nuevo, que no sabe que existen (spec §9.1).
- Desde E35 ([SPEC-BOTS-FOUND](../specs/bots-found.md)) el constructor, en Bronce y con 800 de madera y 400 de
  piedra, lleva un aldeano a un sitio libre a 28-96 tiles de su capital (desde E42, de cualquiera de sus ciudades) y funda su segunda ciudad, que juega con
  aldeanos, casas y madera desde una conexión propia. El registro apunta `found` y, cada minuto, `colony`; el resumen,
  cuándo fundó, cuánto tardó la segunda en llegar a 8 de población (la primera casa salió de la medida en E41), y las
  caídas de una de dos
  (`fell` con `kept`). Sembrar las cuentas en Piedra basta: `StockFor` deja lo de fundar de sobra. Desde el repaso del
  2026-11-26, la conexión de campaña sigue al aldeano que va a fundar, y los aldeanos propios que la exploración del
  arranque ve parados lejos de casa (los que dejó una ejecución anterior) vuelven por tramos (suceso `stray`); los
  militares, no. Un aldeano más lejos que el alcance de la exploración (224 tiles) sigue sin recuperarse.
  **Precisión (2026-11-27):** desde E41 ([SPEC-BOTS-ALL-CITIES](../specs/bots-all-cities.md)) cada bot juega todas sus
  ciudades en pie, con una conexión por colonia (hasta cinco por bot: con más de seis bots, el proceso avisa al
  arrancar de que puede pasar de los 32 sockets por IP de `EO_WS_MAX_CONNECTIONS_PER_IP`), y el constructor funda
  hasta el tope de la era de su capital. Si tras la exploración a una ciudad le falta población a la vista, la casa
  barre el mapa entero (16 vistas en el de 512 × 512) y los aldeanos y militares parados lejos vuelven a su ciudad,
  con un plazo de 20 min por cada 160 tiles. El registro apunta `cities` y `colony` (con `origin`) cada minuto,
  `sweep`, y `stray` con `seen`, `home` y `lost`; el resumen, los minutos con alguna ciudad sin jugar, cada colonia por
  su origen con su madera por hora, las fundaciones por ordinal y los varados.
  **Precisión (2026-11-27, repaso de la piedra):** mientras le falte una ciudad hasta el tope, el constructor aparta
  los 400 de piedra de fundar antes de rehacer la muralla o investigar (salvo que la última búsqueda no encontrara
  sitio), y el resumen junta en una línea con `×N` las partidas seguidas contra el mismo blanco que acaban igual (el
  asalto replantado).
  **Precisión (2026-11-27, E42):** el sitio de la siguiente ciudad se busca en el anillo de 28 a 96 de cualquier
  ciudad propia, no sólo de la capital ([SPEC-BOTS-FOUND-SITE](../specs/bots-found-site.md)); el aldeano sigue
  saliendo de la capital, con 10 min de caminata por cada 96 tiles. `found` con `started` lleva `from` (la ciudad del
  anillo) y el resumen cuenta las fundaciones «junto a una colonia».
  **Precisión (2026-11-28, E44):** desde Hierro el saqueador aparta lo que cuestan sus dos arietes (150 de piedra y
  300 de madera) antes de elaborar y de comerciar, y con su asalto en pie no derriba nada
  ([SPEC-BOTS-RAM-STONE](../specs/bots-ram-stone.md)). El resumen da una línea `arietes:` con la espera de cada ariete
  perdido hasta el siguiente, el tiempo sin ninguno, la piedra por uso (arietes, elaboración, tratos) y las murallas
  derribadas con el asalto en pie; vale también para un registro viejo.
  **Precisión (2026-12-01, E45):** el constructor tiene 2, 3, 4 y 6 guardias según su era, a 4 tiles o menos del centro;
  con la ciudad asaltada, o hasta 60 s después de un golpe de asedio, los entrena antes que nada, y los parados atacan al
  portaestandarte ([SPEC-BOTS-DEFENSE](../specs/bots-defense.md)). `assault` con `suffered` lleva `guards` (los que
  estaban en su puesto) y el resumen da una línea `defensa:`.
- Para una ejecución larga en macOS, `caffeinate -i -s pnpm run bots -- …` evita que el reposo la parta: con la Mac dormida, el servidor descarta los ticks perdidos y las medidas no valen.
- Cada ejecución deja `bots/runs/<fecha>-<semilla>.jsonl` (sin versionar) y, al parar (por `--duracion` o con
  Ctrl-C), imprime el resumen: tiempo hasta cada era, recursos por hora, bajas, saqueos, comercio (tratados, tratos,
  bienes ajenos por trato y por mercado, comisión, caravanas perdidas) y rechazos por código.
- El mundo va a tiempo real: para ver eras y saqueos en una prueba corta, siembra madera y piedra en las cuentas de
  bots con el servidor parado (`EO_DEVSEED_STOCK_FOR=bot_constructor_1,bot_saqueador_1 pnpm run dev:seed`).
- Para verlos, entra con una cuenta propia en el navegador y lleva la vista a sus ciudades (el registro trae sus
  centros en el suceso `start`).

## 4. Infraestructura local: `docker-compose.yml`

Archivo en la raíz del repositorio. Define **exactamente dos servicios**: Postgres 16 y Redis 7. El Game
Server y el frontend se ejecutan **fuera** de Compose durante el desarrollo, para conservar rebuild rápido,
depurador y logs en la terminal.

```yaml
# docker-compose.yml (raíz del repositorio)
services:
  postgres:
    image: postgres:16-alpine
    container_name: empires-postgres
    restart: unless-stopped
    environment:
      POSTGRES_USER: empires
      POSTGRES_PASSWORD: empires_dev_password
      POSTGRES_DB: empires
      # Colación determinista: evita que el orden de texto dependa del locale del host.
      POSTGRES_INITDB_ARGS: '--encoding=UTF8 --locale=C'
    ports:
      - '5432:5432'
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ['CMD-SHELL', 'pg_isready -U empires -d empires']
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  redis:
    image: redis:7-alpine
    container_name: empires-redis
    restart: unless-stopped
    command: ['redis-server', '--appendonly', 'yes', '--save', '']
    ports:
      - '6379:6379'
    volumes:
      - redis_data:/data
    healthcheck:
      test: ['CMD', 'redis-cli', 'ping']
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

volumes:
  postgres_data:
    name: empires_postgres_data
  redis_data:
    name: empires_redis_data
```

Notas de diseño, no cosméticas:

- **Nombre de base y credenciales:** usuario `empires`, contraseña `empires_dev_password`, base **`empires`**
  (no `empires_online`). Es lo que espera `EO_POSTGRES_URL` en `.env.example` y lo que usan `db:psql` y los
  healthchecks. Son **valores de desarrollo local**, no constantes del canon: en producción las credenciales
  vienen del gestor de secretos, ver [configuration.md](./configuration.md#6-manejo-de-secretos).
- **Redis arranca con `--appendonly yes --save ''`**, es decir con AOF y sin snapshots RDB. El AOF es una
  comodidad de desarrollo, **no una garantía de diseño**: Redis es estado *hot/transient* y **nunca** fuente
  de verdad. Si algo se rompe al vaciar Redis, es un bug de diseño, no un problema de configuración — por eso
  merece la pena provocarlo a mano (§6.2). Ver
  [backups.md](./backups.md#2-por-qué-redis-no-se-respalda) y
  [disaster-recovery.md](./disaster-recovery.md#e5-redis-caído-o-vaciado).
- **Volúmenes nombrados** (`empires_postgres_data`, `empires_redis_data`), no bind mounts: evitan los
  problemas de permisos y de rendimiento de NTFS montado en el contenedor.
- **Healthchecks** en ambos servicios, para poder saber cuándo la infraestructura está realmente lista y no
  solo arrancada. `db:up` **no** usa `--wait`: si quieres bloquear hasta `healthy`, añádelo tú (§5.3).

---

## 5. Puesta en marcha paso a paso

### 5.1 Clonar e instalar dependencias

```powershell
git clone <url-del-repo> D:\Desktop\dev\empires-online
cd D:\Desktop\dev\empires-online
pnpm install
```

`pnpm install` resuelve el workspace: `packages/protocol`, `apps/web` y, desde E28, `apps/bots`. En un clon nuevo, compila
después el protocolo: `apps/web` lo importa desde `packages/protocol/dist`, que no se versiona, y sin él
`next dev` responde 500 con «Module not found: Can't resolve '@empires-online/protocol'»:

```bash
pnpm run protocol:build
```

Las dependencias de Go se resuelven aparte, **desde `services/game-server`**:

```powershell
cd services\game-server
go mod download
cd ..\..
```

### 5.2 Crear el `.env` a partir de `.env.example`

`.env.example` está versionado y **no contiene secretos reales**. `.env` está en `.gitignore` y nunca se
sube. **El fichero real es la referencia**: esta guía no lo transcribe, porque la copia que contenía
envejeció y le faltaban `EO_MIGRATE_ON_START`, `EO_AUTH_RATE_LIMIT_PER_MINUTE`,
`EO_AUTH_RATE_LIMIT_BURST` y `EO_TRUST_PROXY_HEADERS`. El significado de cada variable está en
[configuration.md](./configuration.md).

```powershell
Copy-Item .env.example .env
```

```bash
cp .env.example .env
```

Lo que hay que ajustar según el camino:

| Variable | Con Docker (§4) | Sin Docker (§3-bis) |
|---|---|---|
| `EO_POSTGRES_URL` | La de la plantilla, puerto **5432** | Puerto **5433**, el del cluster propio |
| `EO_REDIS_URL` | La de la plantilla | Vacía (estado en proceso) o `redis://localhost:6379/0` si arrancaste Redis en WSL |

El secreto JWT de la plantilla contiene literalmente `dev-only`, y esa cadena es **rechazada al
arrancar** si `EO_ENV=production`. En local funciona; regenerarlo cuesta dos líneas y evita el hábito:

```powershell
$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$secret = [Convert]::ToBase64String($bytes)
(Get-Content .env) -replace '^EO_AUTH_JWT_SECRET=.*', "EO_AUTH_JWT_SECRET=$secret" | Set-Content .env
```

```bash
sed -i "s|^EO_AUTH_JWT_SECRET=.*|EO_AUTH_JWT_SECRET=$(openssl rand -base64 48)|" .env
# macOS (sed de BSD):
sed -i '' "s|^EO_AUTH_JWT_SECRET=.*|EO_AUTH_JWT_SECRET=$(openssl rand -base64 48)|" .env
```

El servidor **carga el `.env` por sí solo** buscándolo hacia arriba desde el directorio actual, y nunca
pisa una variable ya definida en el entorno (§3-bis.3).

En una máquina nueva, créalo desde la plantilla en lugar de copiar el de otra: nada de él es
irremplazable, y `pnpm run pg:init` escribe las URL del almacén de identidad con la contraseña del rol que
crea en el cluster nuevo (§3-bis.1), así que las de otra máquina no servirían.

### 5.3 Levantar la infraestructura

> **Sin Docker**, que es el caso de la máquina de desarrollo de referencia, este paso es `pnpm run pg:init`
> la primera vez y `pnpm run pg:start` después, más Redis en WSL si lo usas: §3-bis. Lo que sigue en esta
> sección es el camino con Docker.

```powershell
pnpm run db:up
```

Equivalente directo:

```powershell
docker compose up -d postgres redis
```

`db:up` **no** espera a los healthchecks. Si quieres bloquear hasta que ambos estén `healthy` —lo sensato
antes de lanzar tests—, añade `--wait` a mano:

```powershell
docker compose up -d --wait postgres redis
```

Verificación:

```powershell
docker compose ps
# postgres  empires-postgres  running (healthy)  0.0.0.0:5432->5432/tcp
# redis     empires-redis     running (healthy)  0.0.0.0:6379->6379/tcp

pnpm run db:logs      # docker compose logs -f postgres redis
```

Tumbar la infraestructura:

```powershell
pnpm run db:down    # docker compose down                                          (conserva volúmenes)
pnpm run db:reset   # docker compose down -v && docker compose up -d postgres redis (BORRA volúmenes)
```

`db:reset` es destructivo y solo tiene sentido en local. En cualquier otro entorno, ver
[backups.md](./backups.md).

### 5.4 Migraciones

Las migraciones viven en `services/game-server/migrations/` con el patrón
`NNNNNN_nombre.up.sql` / `NNNNNN_nombre.down.sql`, están **embebidas en el binario** con `go:embed` y se
aplican con **golang-migrate**, que registra el estado en `schema_migrations` (`version`, `dirty`). Hay
dos formas de aplicarlas, y las dos usan el mismo código (`postgres.Migrate`):

- **Al arrancar el servidor**, si `EO_MIGRATE_ON_START` es verdadera, que es el valor por defecto fuera
  de producción. Es lo habitual en desarrollo: no hay que hacer nada.
- **Con el binario `migrate`** (`cmd/migrate`): `pnpm run db:migrate` aplica las pendientes y
  `pnpm run db:version` muestra la versión y si quedó `dirty`. Es lo que se usa en producción, donde
  la migración al arrancar está desactivada ([ADR-012](../decisions/ADR-012-database-migrations.md)).

Migraciones existentes hoy:

| Archivo | Contenido |
|---|---|
| `000001_initial_schema` | Esquema completo: `civilizations`, `factions`, `eras`, `players`, `world_state`, `world_chunks`, `cities`, `units`, `unit_movements`, `sessions`, `idempotency_keys` (eliminada en `000004`), `territories`, `territory_control`, `safe_zones`, `treaties`, `garrisons`, `world_events` |
| `000002_seed_catalogs` | Catálogos: civilizaciones ROMAN/BYZANTINE/PERSIAN/NORSE, facciones ORDER/CHAOS/NEUTRAL, eras STONE_AGE(20)/BRONZE_AGE(50)/IRON_AGE(100)/CASTLE_AGE(150) |
| `000003_territory_control_version` | Columna `version` de `territory_control`, para la concurrencia optimista del cambio de dueño |
| `000004_drop_idempotency_keys` | Elimina `idempotency_keys`, que nunca tuvo escritor ([ADR-014](../decisions/ADR-014-command-idempotency.md)) |
| `000005_players_without_credentials` | Elimina `players.password_hash`: la identidad vive en el almacén de `apps/web` ([ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)) |
| `000006_economy_wood` | Primer slice de economía ([economy-wood.md](../specs/economy-wood.md)): `city_stocks`, `unit_tasks`, `buildings`, `city_productions` y el estado `WORKING` en `units_status_valid` |

El almacén de identidad de `apps/web` tiene sus propias migraciones (`apps/web/identity/migrations.mjs`): las aplica el servidor de Next.js al arrancar y `pnpm run identity:migrate`.

Si una migración falla a medias, golang-migrate marca el esquema como **`dirty`** y el servidor **se
niega a arrancar**, con un mensaje que nombra la versión afectada. Es deliberado: continuar sería
adivinar. Ver §10.3. Detalles en [../database/schema.md](../database/schema.md) y
[../database/migrations.md](../database/migrations.md).

### 5.5 Datos iniciales

Llegan por cuatro vías distintas:

1. **Catálogos** (`civilizations`, `factions`, `eras`): los siembra la migración `000002`.
2. **Mundo**: el primer arranque contra una base vacía crea `world_state` con su `epoch_ms`, guarda los
   256 chunks de `world_chunks` y siembra la rejilla de 64 territorios con su fila de control.
3. **Jugadores y ciudades**, uno a uno, por el formulario de la web (`pnpm run web:dev`) o por su API, que
   da de alta la cuenta en el almacén de identidad y pide al Game Server que funde al jugador:

   ```powershell
   curl.exe -X POST http://localhost:3000/api/auth/register `
     -H "Content-Type: application/json" `
     -d '{\"username\":\"tester\",\"password\":\"un-password-largo\"}'
   ```

   La fundación ejecuta primero una transacción atómica en PostgreSQL —jugador, ciudad, 3 `VILLAGER` y, si
   el territorio del centro está libre, su control— y sólo después incorpora al jugador al mundo en RAM.
   El emplazamiento es **determinista**: búsqueda en espiral desde una semilla derivada del nombre, con
   entorno despejado de radio 3 y 24 tiles de separación entre centros. `username` debe casar con
   `^[A-Za-z0-9_-]{3,24}$`. Hacen falta los dos procesos arrancados y el almacén de identidad creado
   (`pnpm run pg:identity`) ([ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)).
4. **Un mundo de prueba completo**, con varios jugadores y safe zones: `pnpm run dev:seed`, con el
   servidor parado (§3-bis.8).

**El terreno se regenera desde la semilla en cada arranque.** `world_chunks` guarda una copia para
auditoría y para permitir mapas editados en el futuro, pero **no es la fuente primaria**. Destruir la
base y volver a arrancar reconstruye **el mismo mundo byte a byte** mientras `EO_WORLD_SEED` no cambie.

### 5.6 Arrancar el Game Server

```powershell
pnpm run server:run
```

Equivalente:

```powershell
cd services\game-server
go run ./cmd/server
```

No hay *hot reload*: tras cambiar código Go hay que parar el proceso y volver a lanzarlo.

Salida esperada (JSON estructurado, `log/slog`), con el loop a 10 Hz y los endpoints operativos:

```powershell
curl.exe http://localhost:8080/health   # 200 siempre que el proceso viva
curl.exe http://localhost:8080/ready    # 200 solo si Postgres + Redis + loop están OK
curl.exe http://localhost:9090/metrics  # exposición Prometheus
```

La semántica exacta de `/health` y `/ready` está en [monitoring.md](./monitoring.md#3-endpoints-de-salud).

### 5.7 Arrancar el cliente

```powershell
pnpm run web:dev     # http://localhost:3000
```

No necesita `.env.local`: el servidor de Next.js lee el `.env` de la raíz (sin pisar el entorno). Del
navegador sólo sale una variable pública, con su valor por defecto en `apps/web/next.config.mjs`:

| Variable | Por defecto | Para qué |
|---|---|---|
| `NEXT_PUBLIC_GAME_SERVER_WS_URL` | `ws://localhost:8080/ws` | WebSocket del juego |

**El cliente emite el game ticket** ([ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)): el
alta y el login son route handlers de Next.js (`/api/auth/register`, `/api/auth/login`), que guardan la cuenta en
el almacén de identidad, abren una sesión con la cookie `eo_session` y responden con el ticket. Cada reconexión
pide uno nuevo a `/api/auth/ticket`. Por eso el servidor de Next.js necesita `EO_AUTH_JWT_SECRET` —el mismo del
Game Server— y `EO_IDENTITY_POSTGRES_URL`; al arrancar aplica las migraciones del almacén y, si no puede, no
arranca. Para fundar al jugador llama al **listener interno** del Game Server, `EO_GAME_SERVER_INTERNAL_URL`
(`http://localhost:8081`, el `EO_INTERNAL_ADDR` del servidor): un `.env` anterior a
[ADR-021](../decisions/ADR-021-game-server-perimeter.md) que siga apuntando a `8080` hace que el alta falle
con `503 GAME_SERVER_UNAVAILABLE`, porque en `8080` esas rutas ya no existen.

Si el puerto 3000 está ocupado por otra aplicación, el script `dev` lo fija y fallará con
`EADDRINUSE`. Arranca Next.js en otro puerto directamente. La web y su API viven en el mismo origen, pero el Game Server
sólo acepta el WebSocket desde los orígenes de `EO_WS_ALLOWED_ORIGINS`: añade allí el nuevo
(`http://localhost:3001`) y reinicia el servidor. Y pasa el mismo origen al humo: `node scripts/smoke.mjs --web http://localhost:3001`.

```powershell
pnpm --filter @empires-online/web exec next dev --port 3001
```

## 6. Conectarse a Postgres y a Redis sin `psql` ni `redis-cli`

Las imágenes `postgres:16-alpine` y `redis:7-alpine` traen los clientes dentro, así que por el camino
de Docker no hace falta instalarlos en el host.

> **Por el camino de §3-bis los comandos son otros**, y esta sección entera no aplica:
>
> | | Docker (esta sección) | Sin Docker (§3-bis) |
> |---|---|---|
> | Postgres | `docker compose exec postgres psql …` | `pnpm run pg:psql` — el `psql` del host, en `C:\Program Files\PostgreSQL\16\bin` |
> | Redis | `docker compose exec redis redis-cli` | `wsl -d Ubuntu -- redis-cli` |
>
> `pnpm run pg:psql` acepta argumentos igual que `psql`:
> `pnpm run pg:psql -- -d empires_test -c "SELECT version, dirty FROM schema_migrations;"`

### 6.1 Postgres

```powershell
# Shell interactiva (atajo: pnpm run db:psql)
docker compose exec postgres psql -U empires -d empires

# Consulta puntual (no interactiva)
docker compose exec postgres psql -U empires -d empires -c "SELECT version, dirty FROM schema_migrations;"

# Inspeccionar movimientos activos
docker compose exec postgres psql -U empires -d empires -c "SELECT id, unit_id, status, start_time_ms, arrival_time_ms FROM unit_movements WHERE status = 'ACTIVE';"

# Volcado lógico a un archivo del host (no hay script: se invoca a mano)
docker compose exec -T postgres pg_dump -U empires -d empires > .\backup-local.sql
```

Atajo disponible: `pnpm run db:psql`. Recuerda que la base se llama **`empires`**, no `empires_online`.

### 6.2 Redis

```powershell
# Shell interactiva (atajo: pnpm run db:redis)
docker compose exec redis redis-cli

# Claves de presencia, idempotencia y anti-replay del ticket
docker compose exec redis redis-cli --scan --pattern "presence:player:*"
docker compose exec redis redis-cli --scan --pattern "idem:*"
docker compose exec redis redis-cli --scan --pattern "ticket:jti:*"
docker compose exec redis redis-cli TTL "presence:player:<playerId>"

# Vaciar Redis a propósito, para verificar que el sistema degrada y no se rompe
docker compose exec redis redis-cli FLUSHALL
```

Atajo: `pnpm run db:redis`.

> El ejercicio de `FLUSHALL` con jugadores conectados debería hacerse al menos una vez por cada
> desarrollador. El resultado esperado está descrito en
> [disaster-recovery.md](./disaster-recovery.md#e5-redis-caído-o-vaciado): degradación temporal, cero pérdida
> de estado durable. En particular, **vaciar Redis no expulsa a nadie ni dispara `OFFLINE_PENDING`**: esa
> transición la decide el game loop en RAM comparando contra `DisconnectGrace` (= `EO_PRESENCE_TTL_SECONDS`,
> 30 s), no leyendo la expiración de la clave de Redis.

---

## 7. Flujo de trabajo diario

```bash
# 1. Infraestructura. Sin Docker (§3-bis):
pnpm run pg:start
wsl -d Ubuntu -- bash -lc 'redis-cli ping || redis-server --daemonize yes --save "" --appendonly no'   # sólo si usas Redis
#    Con Docker (otros entornos):  pnpm run db:up

# 2. Sincronizar. Las migraciones nuevas se aplican solas en el siguiente arranque.
git pull
pnpm install

# 3. Servidor, y cliente si hace falta
pnpm run server:run
pnpm run web:dev

# 4. Antes de empujar: la verificación completa, con los servidores PARADOS (§1)
pnpm run verify
```

`pnpm run verify` encadena exactamente esto, en este orden:

```
protocol:build → docs:check → secrets:scan → lint → typecheck → test → scripts:test
  → server:fmt:check → server:vet → server:vet:integration → server:test
```

Regenera el JSON Schema, verifica la integridad de `docs/`, escanea el repositorio y su historia en busca de secretos, pasa el lint de determinismo, comprueba tipos, ejecuta los tests de
Vitest y los de los scripts de Node, comprueba el formato de Go, pasa `go vet` con y sin la etiqueta
`integration` y ejecuta `go test ./...`. **No ejecuta los tests de integración ni el detector de
carreras**: eso es §9, y en la CI lo cubren los jobs `integration` y `game-server`.

**`pnpm run verify:full`** (`scripts/verify.sh`, desde 2026-11-17) es la verificación que un slice tiene que pasar
antes de darse por hecho ([AGENTS.md](../../AGENTS.md) §5): todo lo anterior **más** la integración de Go
(`-tags=integration`, con PostgreSQL y Redis de tests en marcha) y la de la web, `protocol:test` y `protocol:check`, los
tests de `apps/bots` (desde E28), y el build de la web con los canarios de la CI seguido del escaneo del bundle. Corre en serie, espera antes de cada paso a
que no haya otra suite en marcha, para en el primer fallo y se puede retomar con `pnpm run verify:full -- --desde
<paso>`. Sin el detector de carreras, que sigue siendo de la CI.

Si tocas `packages/protocol`, **regenera el JSON Schema antes de compilar Go**: los esquemas Zod son la
fuente de verdad, el build exporta `packages/protocol/schema/v1/*.json` **y su espejo en
`services/game-server/internal/protocol/schema/v1/`**, que el Game Server embebe con `go:embed`. Un espejo
desactualizado hace fallar los contract tests con un diff confuso.

```powershell
pnpm run protocol:build     # exporta y actualiza el espejo
pnpm run protocol:check     # falla si el espejo ha derivado, sin escribir nada (apto para CI)
```

Orden ritual tras cambiar el protocolo: `protocol:build → protocol:test → server:test → server:run`.

---

## 8. Tabla de scripts pnpm

Contrato de tareas del monorepo, tal y como está en `package.json`. Si un documento menciona una tarea
que no está aquí, no existe.

| Script | Qué hace |
|---|---|
| `db:up` / `db:down` / `db:reset` / `db:logs` | PostgreSQL y Redis en `docker compose`. `db:reset` **destruye** los volúmenes |
| `db:psql` / `db:redis` | Consola dentro de los contenedores. Sin Docker no sirven: usa `pg:psql` y `wsl -d Ubuntu -- redis-cli` |
| `db:migrate` / `db:version` | Binario `cmd/migrate`: aplica las migraciones pendientes / muestra la versión y si está `dirty`. Sirven con y sin Docker |
| `pg:init` / `pg:start` / `pg:stop` / `pg:status` / `pg:destroy` | Cluster propio de PostgreSQL en `.pgdata/`, puerto 5433 (§3-bis.1) |
| `pg:psql` | `psql` contra ese cluster; acepta argumentos tras `--` |
| `dev:seed` | Jugadores y safe zones de prueba en la base de desarrollo, con el servidor parado, y sus cuentas en el almacén de identidad (§3-bis.8) |
| `pg:identity` | Rol y bases del almacén de identidad de `apps/web`, con contraseña aleatoria escrita sólo en `.env` (§3-bis.1) |
| `identity:migrate` | Aplica las migraciones del almacén de identidad (el servidor de Next.js también lo hace al arrancar) |
| `identity:sweep [límite]` | Resuelve las cuentas `PENDING` abandonadas preguntando al Game Server, que debe estar en marcha; sale con 2 si no contestó ([ADR-020](../decisions/ADR-020-stale-pending-accounts.md)) |
| `protocol:build` / `protocol:test` / `protocol:check` | JSON Schema desde Zod / tests del protocolo / deriva del esquema sin escribir |
| `server:tidy` | `go mod tidy` |
| `server:build` | `node scripts/build-server.mjs`: compila el binario del servidor |
| `server:run` | `go run ./cmd/server` |
| `server:test` | `go test ./...` |
| `server:test:integration` | `go test -tags=integration ./...`; necesita además `EO_INTEGRATION=1` (§9) |
| `server:vet` / `server:vet:integration` | `go vet`, sin y con la etiqueta `integration` |
| `server:fmt` / `server:fmt:check` | `gofmt -l -w .` / sólo lista |
| `web:dev` / `web:build` | Cliente Next.js en desarrollo / build de producción |
| `smoke` | Vertical slice completo contra el Game Server y la web en marcha (§3-bis.9) |
| `bots` | Bots que juegan por el WebSocket contra el Game Server y la web en marcha, con un registro JSONL en `bots/runs/` y un resumen al terminar (§3-bis.10, [SPEC-BOTS](../specs/bots.md)) |
| `docs:check` | Enlaces, anclas, mayúsculas de rutas, invariantes citados y ADR existentes |
| `secrets:scan` | Escaneo de secretos del árbol versionado y de toda la historia (`INV-SEC-006`); el del bundle del cliente lo hace la CI tras construirlo con valores canario: a mano, `node scripts/scan-secrets.mjs --bundle apps/web/.next/static` |
| `scripts:test` | Tests de los scripts de `scripts/`, con el runner de Node |
| `lint` | `node scripts/lint-determinism.mjs`: el núcleo determinista no lee el reloj real ni el azar global (`EO-017`). Después, el `lint` de cada paquete que lo declare; ninguno lo hace todavía |
| `typecheck` / `test` | Recursivos sobre el workspace |
| `verify` | La cadena completa de §7 |

Todos los scripts `server:*`, `db:migrate`, `db:version` y `dev:seed` hacen `cd services/game-server`
por ti: es ahí donde vive el `go.mod`.

---

## 9. Ejecutar los tests

Los niveles y su intención están en [../testing/strategy.md](../testing/strategy.md). Aquí sólo la
mecánica local. No hay scripts `test:unit`, `test:contract` ni `test:simulation`: todo el Go va por
`server:test`, y lo separan los paquetes, no los comandos.

| Qué | Comando | Necesita |
|---|---|---|
| Protocolo (TypeScript) | `pnpm run protocol:test` | Nada |
| Cliente (TypeScript) | `pnpm --filter @empires-online/web test` | Nada |
| Deriva del JSON Schema | `pnpm run protocol:check` | Nada |
| Go: unit, contract, simulation y e2e de transporte | `pnpm run server:test` | Nada |
| Go con detector de carreras | `go test -race ./...` | Compilador de C: en Windows, desde WSL (§3-bis.7) |
| Integración (PostgreSQL + Redis reales) | Ver abajo | La base **`empires_test`**, Redis y `EO_INTEGRATION=1` |
| Carga (k6) | — | **Fuera de MVP** |

Los tests de integración tienen **dos** puertas, y hacen falta las dos: la etiqueta de compilación
`integration` y la variable `EO_INTEGRATION=1`. Sin la variable **se saltan** (`t.Skip`) en lugar de
fallar; comprueba la salida por `--- SKIP`. Además vacían todas las tablas al empezar cada test, así
que **se niegan a ejecutarse** si la base no termina en `_test` o si Redis apunta al índice 0
([../testing/integration-tests.md](../testing/integration-tests.md) §2.2).

Sin Docker, contra el cluster propio, que `pg:init` ya creó con la base `empires_test`:

```powershell
$env:EO_INTEGRATION = "1"
$env:EO_TEST_POSTGRES_URL = "postgres://empires:empires_dev_password@localhost:5433/empires_test?sslmode=disable"
$env:EO_TEST_REDIS_URL = "redis://localhost:6379/1"
pnpm run server:test:integration
```

Con Docker hay que crear la base de tests una vez; después basta con `EO_INTEGRATION=1`, porque los
valores por defecto apuntan a `localhost:5432/empires_test` y a `localhost:6379/1`:

```bash
docker compose exec -T postgres psql -U empires -d postgres -c "CREATE DATABASE empires_test OWNER empires;"
EO_INTEGRATION=1 pnpm run server:test:integration
```

Para la suite completa con `-race`, que es lo que ejecuta el job `integration` de la CI, ver §3-bis.7.

Los tests de integración del **almacén de identidad** son de Vitest, en `apps/web`, con la misma puerta
(`EO_INTEGRATION=1`) y la misma negativa a correr contra una base que no termine en `_test`. Las URL las deja
`pnpm run pg:identity` en el `.env`; `EO_TEST_POSTGRES_URL` hace falta para el test que comprueba que el rol de
identidad no puede abrir la base del juego:

```powershell
$env:EO_INTEGRATION = "1"
$env:EO_TEST_IDENTITY_POSTGRES_URL = "<la de tu .env>"
$env:EO_TEST_POSTGRES_URL = "postgres://empires:empires_dev_password@localhost:5433/empires_test?sslmode=disable"
pnpm --filter @empires-online/web exec vitest run src/server/store.integration.test.ts
```
**Estado:** en verde, en local por los dos caminos y en la CI.

---

## 10. Solución de problemas frecuentes

### 10.1 Puerto ocupado (5432, 6379, 8080, 8081, 9090, 3000)

Síntoma: `Ports are not available: ... bind: An attempt was made to access a socket in a way forbidden`,
o el Game Server muere al arrancar con `address already in use`.

```powershell
# Quién ocupa el puerto
netstat -ano | Select-String ":5432"
Get-Process -Id <PID>
```

```bash
lsof -i :5432        # Linux/macOS
```

Causas típicas y remedio:

- **Un Postgres instalado en el host** escuchando en 5432. Detén el servicio, o cambia el mapeo del
  contenedor a `"5433:5432"` y actualiza `EO_POSTGRES_URL` al puerto 5433.
- **Un `docker compose` anterior de otro proyecto**: `docker ps` y `docker stop <container>`.
- **Windows reservó el rango dinámico** (`netsh interface ipv4 show excludedportrange protocol=tcp`).
  Si el puerto cae en un rango excluido, cámbialo; no intentes forzarlo.

Nunca resuelvas esto matando procesos a ciegas: `Stop-Process` sobre el PID equivocado puede tirar el propio
Docker Desktop.

### 10.2 El daemon de Docker está apagado

Síntoma: cualquier comando `docker compose …` falla con `Cannot connect to the Docker daemon`, o
`pnpm run server:test:integration` falla al conectar a Postgres.

Diagnóstico y arreglo: §3. Recuerda que `docker --version` responde igualmente con el daemon apagado; usa
`docker info`. Tras arrancar Docker Desktop, vuelve a ejecutar `pnpm run db:up` (es idempotente).

### 10.3 Migración fallida: el esquema queda `dirty`

Síntoma: el servidor **se niega a arrancar** con un mensaje del tipo
`el esquema está marcado como dirty en la versión N: requiere intervención manual`.

Es golang-migrate diciendo que una migración anterior falló a medias. Continuar automáticamente sería
adivinar, así que el arranque se aborta a propósito.

1. **Lee el error real** de la ejecución que falló. Casi siempre es un `CHECK` violado por datos de semilla,
   o un `NOT NULL` añadido sobre una columna con filas existentes.
2. Inspecciona el estado:

   ```powershell
   docker compose exec postgres psql -U empires -d empires -c "SELECT version, dirty FROM schema_migrations;"
   ```

3. Corrige el `.up.sql` causante.
4. **En local, la salida sin drama es reconstruir:** `pnpm run db:reset` y volver a arrancar el servidor, que
   reaplicará las migraciones desde cero. El mundo se regenera idéntico desde `EO_WORLD_SEED`, así que no
   pierdes nada irremplazable.

En cualquier entorno **que no sea local**, esta ruta no existe: un esquema `dirty` es un incidente con
persona al mando. Ver [disaster-recovery.md](./disaster-recovery.md#e7-despliegue-defectuoso), y el
procedimiento de [backups.md](./backups.md#7-backup-lógico-previo-a-migración-destructiva) y
[deployment.md](./deployment.md#7-rollback).

### 10.4 WSS en local: usa `ws://`, sin TLS

En producción el transporte es **WSS** (canon §13) y lo termina el reverse proxy
(ver [deployment.md](./deployment.md#4-reverse-proxy-y-terminación-tls)). En local **no hay proxy ni
certificado**: el Game Server escucha HTTP plano en `EO_HTTP_ADDR=:8080` y el cliente debe conectar a
`ws://localhost:8080/ws`.

Errores típicos y su causa:

| Síntoma en el navegador | Causa | Remedio |
|---|---|---|
| `SecurityError: An insecure WebSocket connection may not be initiated from a page loaded over HTTPS` | La página va por `https://` y el WS por `ws://` | Sirve el frontend en `http://localhost:3000` (por defecto en `web:dev`) |
| `WebSocket connection failed` inmediato | `NEXT_PUBLIC_GAME_SERVER_WS_URL` apunta a `wss://localhost:8080/ws` | Corrige a `ws://localhost:8080/ws` |
| `WebSocket connection failed` inmediato y el servidor registra «origen rechazado en el upgrade de WebSocket» | La página se sirve desde un origen que no está en `EO_WS_ALLOWED_ORIGINS` (otro puerto, `127.0.0.1` en vez de `localhost`): el upgrade responde `403` | Añade ese origen exacto a la lista, o déjala vacía en local para admitir cualquiera |
| Conexión abierta y cierre `4401` | `EO_AUTH_JWT_SECRET` distinto entre Next y Game Server, ticket ya expirado (TTL 60 s más 30 s de margen) o relojes desfasados más de 30 s entre las dos máquinas | Iguala el secreto; no reutilices tickets; sincroniza los relojes |
| Cierre `4408` a los 5 s | El cliente no envió `session.hello` a tiempo | Revisa el orden: `session.hello` debe ser el **primer** mensaje |
| Cierre `4429` | Superaste 20 msg/s con burst 40 | Es el rate limit funcionando; no lo subas para "arreglarlo" |

`localhost` se considera *secure context*, así que no hace falta certificado en desarrollo. **No generes
certificados autofirmados para local**: añade fricción y esconde justamente los problemas de configuración
del proxy que quieres detectar en staging.

### 10.5 El servidor arranca pero `/ready` devuelve 503

`/health` responde 200 (el proceso vive) pero `/ready` no. Por definición, `/ready` comprueba Postgres,
Redis y que el game loop siga latiendo (umbral de 5 s de silencio). El cuerpo de la respuesta trae un mapa
`checks` con una entrada por dependencia — `postgres`, `redis` y `game_loop` — que dice exactamente cuál
falla. Léelo antes de adivinar:

```powershell
curl.exe http://localhost:8080/ready
docker compose ps                       # ¿healthy ambos?
curl.exe http://localhost:9090/metrics | Select-String "eo_game_tick"
```

Si `eo_game_tick_duration_seconds_count` no aumenta entre dos lecturas, el loop está bloqueado: casi siempre
por I/O síncrono introducido por error dentro del tick, algo que el canon prohíbe explícitamente
(ver [../architecture/game-loop.md](../architecture/game-loop.md)).

### 10.6 Go no encuentra el módulo / build lento la primera vez

`go mod download` en frío descarga toda la caché de módulos: puede tardar varios minutos y no es un cuelgue.
Si aparece `go: cannot find main module`, estás fuera de `services/game-server`; los scripts de pnpm ya
hacen `cd` por ti, así que prefiérelos a invocar `go` a mano.

---

## 11. Qué NO existe en el entorno local

Marcado explícitamente para que nadie lo busque:

- **Scripts `db:seed`, `db:dump`, `db:nuke`, `server:dev`, `redis:cli`, `format`, `test:unit`,
  `test:integration`, `test:contract`, `test:simulation`, `test:recovery`**: no existen. Los reales
  están en §8; la siembra de desarrollo es `dev:seed`.
- **Subcomandos del binario del servidor**: no existen. `empires-server` hace una sola cosa, arrancar.
  Las migraciones explícitas tienen su propio binario, `cmd/migrate` (§5.4).
- **Emisión del game ticket desde el Game Server**: ya no existe. La hacen las rutas `/api/auth/*` de
  Next.js ([ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)); el Game Server sólo la verifica.
- **ESLint**: no hay. `pnpm run lint` sólo ejecuta el lint de determinismo de Go.
- **Combate, tecnologías, comercio, clanes, chat, ranking**: todavía no existen. De la economía sólo existe
  la madera ([economy-wood.md](../specs/economy-wood.md)): un recurso, la casa y el entrenamiento de aldeanos.
  **Precisión (2026-11-18):** desde entonces existen el combate, la piedra y los bienes, el comercio y las caravanas,
  los clanes con su canal, los mensajes y, desde E25, las tecnologías ([technologies.md](../specs/technologies.md));
  el estado de cada slice está en [../README.md](../README.md) §5. Sigue sin existir el ranking.
- **Tests de carga (k6)**: fuera de MVP.
- **Hot reload de configuración o de código Go**: cambiar una variable `EO_` o el código exige reiniciar
  el proceso.
- **TLS en local**: intencionalmente ausente (§10.4).
- **Makefile**: no existe y no se creará; `make` no está instalado.

## Referencias

- [configuration.md](./configuration.md) — referencia completa de variables `EO_`.
- [deployment.md](./deployment.md) — despliegue de frontend y Game Server.
- [monitoring.md](./monitoring.md) — métricas, logs, `/health` y `/ready`.
- [backups.md](./backups.md) · [disaster-recovery.md](./disaster-recovery.md)
- [../architecture/game-loop.md](../architecture/game-loop.md) — fases del tick.
- [../database/schema.md](../database/schema.md) — esquema real de la migración `000001`.
- [../database/migrations.md](../database/migrations.md) — diseño y ciclo de vida de las migraciones.
- [../testing/strategy.md](../testing/strategy.md) — niveles de test y Definition of Done.
- [../decisions/ADR-012-database-migrations.md](../decisions/ADR-012-database-migrations.md) — migraciones SQL embebidas.
