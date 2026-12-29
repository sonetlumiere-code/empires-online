-- Deshace 000034: cada ancla vuelve a la mitad de su distancia al centro. Toda
-- ancla está a 0 o ±2 del centro en cada eje, así que la división es exacta.

UPDATE buildings b
   SET x = c.center_x + (b.x - c.center_x) / 2,
       y = c.center_y + (b.y - c.center_y) / 2
  FROM cities c
 WHERE c.id = b.city_id
   AND (b.x, b.y) <> (c.center_x, c.center_y);
