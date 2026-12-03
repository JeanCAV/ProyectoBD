USE heladeria_db;

-- Usuario Administrador (acceso total + permiso para crear otros admins y empleados)
CREATE USER IF NOT EXISTS 'admin'@'localhost' IDENTIFIED BY 'Admin2026!';
GRANT ALL PRIVILEGES ON heladeria_db.* TO 'admin'@'localhost' WITH GRANT OPTION;
GRANT CREATE USER ON *.* TO 'admin'@'localhost' WITH GRANT OPTION;

-- Usuario Empleado (solo consulta productos/empleados/lista de compras/rol y registra movimientos)
CREATE USER IF NOT EXISTS 'empleado'@'localhost' IDENTIFIED BY 'Empleado2026!';
GRANT SELECT ON heladeria_db.producto TO 'empleado'@'localhost';
GRANT SELECT ON heladeria_db.empleado TO 'empleado'@'localhost';
GRANT SELECT ON heladeria_db.usuario TO 'empleado'@'localhost';
GRANT SELECT ON heladeria_db.vista_lista_compras TO 'empleado'@'localhost';
GRANT SELECT, INSERT ON heladeria_db.movimiento TO 'empleado'@'localhost';
FLUSH PRIVILEGES;

-- Registrar ambos perfiles en la tabla usuario
INSERT IGNORE INTO usuario (username, rol, activo) VALUES
('admin', 'admin', TRUE),
('empleado', 'empleado', TRUE);

FLUSH PRIVILEGES;
