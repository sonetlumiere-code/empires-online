-- SPEC-CITY-SCALE (docs/specs/city-scale.md) §4.6, ADR-055 §6: la ciudad pasa a
-- un bloque de 7 × 7 y un edificio se guarda por el ancla de su hueco, a 2 tiles
-- del centro. Cada edificio que no está en el tile del centro (ahí va la
-- muralla) se aleja al doble en su dirección: el de la esquina sigue en la
-- esquina (RN-SCALE-009). Ninguna ciudad cambia de centro. También las filas
-- DESTROYED, para que toda la tabla hable de anclas.
--
-- buildings_unique_tile se comprueba fila a fila durante el UPDATE. No choca: en
-- una ciudad, los sitios viejos están a distancia 1 del centro y los nuevos, a 2;
-- y dos ciudades están a 24 tiles o más.

UPDATE buildings b
   SET x = c.center_x + 2 * (b.x - c.center_x),
       y = c.center_y + 2 * (b.y - c.center_y)
  FROM cities c
 WHERE c.id = b.city_id
   AND (b.x, b.y) <> (c.center_x, c.center_y);
