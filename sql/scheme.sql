-- Descomenta la siguiente línea SOLO si quieres borrar todo y empezar desde cero:
-- DROP DATABASE IF EXISTS heladeria_db;

CREATE DATABASE IF NOT EXISTS heladeria_db
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE heladeria_db;

-- 1. EMPLEADO
CREATE TABLE IF NOT EXISTS empleado (
    id_empleado INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(60) NOT NULL,
    apellido VARCHAR(60) NOT NULL,
    telefono VARCHAR(20),
    activo BOOLEAN NOT NULL DEFAULT TRUE
);

-- 2. USUARIO (Perfiles de acceso y roles)
CREATE TABLE IF NOT EXISTS usuario (
    id_usuario INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    rol ENUM('admin', 'empleado') NOT NULL,
    id_empleado INT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado)
        ON DELETE SET NULL
);

-- 3. PROVEEDOR
CREATE TABLE IF NOT EXISTS proveedor (
    id_proveedor INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    telefono VARCHAR(20),
    direccion VARCHAR(150)
);

-- 4. PRODUCTO (Superentidad)
CREATE TABLE IF NOT EXISTS producto (
    id_producto INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    unidad_medida ENUM('unidad', 'kg', 'litro', 'paquete', 'oz') NOT NULL,
    tipo ENUM('helado', 'vaso', 'insumo') NOT NULL,
    cantidad_actual DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (cantidad_actual >= 0),
    cantidad_minima DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (cantidad_minima >= 0),
    cantidad_optima DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (cantidad_optima >= 0),
    -- Atributo derivado (RF-06)
    estado VARCHAR(15) GENERATED ALWAYS AS (
        CASE
            WHEN cantidad_actual <= 0 THEN 'Agotado'
            WHEN cantidad_actual <= cantidad_minima THEN 'Bajo'
            ELSE 'Disponible'
        END
    ) VIRTUAL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    id_proveedor INT NULL,
    CONSTRAINT fk_producto_proveedor
        FOREIGN KEY (id_proveedor) REFERENCES proveedor(id_proveedor)
        ON DELETE SET NULL
);

-- Subentidades de PRODUCTO
CREATE TABLE IF NOT EXISTS helado (
    id_producto INT PRIMARY KEY,
    sabor VARCHAR(60) NOT NULL,
    presentacion_oz INT NOT NULL CHECK (presentacion_oz IN (9, 12, 16)),
    incluye_toppings BOOLEAN NOT NULL DEFAULT FALSE,
    FOREIGN KEY (id_producto) REFERENCES producto(id_producto)
);

CREATE TABLE IF NOT EXISTS vaso (
    id_producto INT PRIMARY KEY,
    capacidad_oz INT NOT NULL CHECK (capacidad_oz IN (9, 12, 16)),
    FOREIGN KEY (id_producto) REFERENCES producto(id_producto)
);

CREATE TABLE IF NOT EXISTS insumo (
    id_producto INT PRIMARY KEY,
    tipo_insumo ENUM('topping', 'acompañamiento', 'salsa', 'desechable') NOT NULL,
    FOREIGN KEY (id_producto) REFERENCES producto(id_producto)
);

-- 5. COMPRA
CREATE TABLE IF NOT EXISTS compra (
    id_compra INT AUTO_INCREMENT PRIMARY KEY,
    fecha DATE NOT NULL,
    id_proveedor INT NOT NULL,
    numero_factura VARCHAR(50),
    INDEX idx_compra_fecha (fecha),
    FOREIGN KEY (id_proveedor) REFERENCES proveedor(id_proveedor)
);

-- Relación N:M COMPRA - PRODUCTO (contiene)
CREATE TABLE IF NOT EXISTS detalle_compra (
    id_compra INT NOT NULL,
    id_producto INT NOT NULL,
    cantidad DECIMAL(10,2) NOT NULL CHECK (cantidad > 0),
    precio_unitario DECIMAL(10,2) NOT NULL CHECK (precio_unitario >= 0),
    PRIMARY KEY (id_compra, id_producto),
    FOREIGN KEY (id_compra) REFERENCES compra(id_compra),
    FOREIGN KEY (id_producto) REFERENCES producto(id_producto)
);

-- Relación N:M EMPLEADO - PRODUCTO (registra_movimiento)
CREATE TABLE IF NOT EXISTS movimiento (
    id_movimiento INT AUTO_INCREMENT PRIMARY KEY,
    id_empleado INT NOT NULL,
    id_producto INT NOT NULL,
    fecha_hora DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    tipo_movimiento ENUM('entrada', 'salida', 'cierre', 'ajuste') NOT NULL,
    cantidad DECIMAL(10,2) NOT NULL CHECK (cantidad >= 0),
    observaciones VARCHAR(255),
    INDEX idx_movimiento_fecha (fecha_hora),
    FOREIGN KEY (id_empleado) REFERENCES empleado(id_empleado),
    FOREIGN KEY (id_producto) REFERENCES producto(id_producto)
);

-- Relación N:M HELADO - INSUMO
CREATE TABLE IF NOT EXISTS helado_insumo (
    id_helado INT NOT NULL,
    id_insumo INT NOT NULL,
    cantidad_requerida DECIMAL(10,2) NOT NULL CHECK (cantidad_requerida > 0),
    PRIMARY KEY (id_helado, id_insumo),
    FOREIGN KEY (id_helado) REFERENCES helado(id_producto),
    FOREIGN KEY (id_insumo) REFERENCES insumo(id_producto)
);

-- ==========================================
-- VISTAS DEL SISTEMA
-- ==========================================

CREATE OR REPLACE VIEW vista_lista_compras AS
SELECT
    p.id_producto,
    p.nombre AS producto,
    p.tipo,
    p.cantidad_actual,
    p.cantidad_minima,
    p.cantidad_optima,
    p.estado,
    GREATEST(p.cantidad_optima - p.cantidad_actual, 0) AS cantidad_sugerida
FROM producto p
WHERE p.activo = TRUE
  AND p.estado IN ('Bajo', 'Agotado');

CREATE OR REPLACE VIEW vista_totales_compra AS
SELECT
    c.id_compra,
    c.fecha,
    pr.nombre AS proveedor,
    c.numero_factura,
    SUM(dc.cantidad * dc.precio_unitario) AS total_compra
FROM compra c
JOIN proveedor pr ON c.id_proveedor = pr.id_proveedor
JOIN detalle_compra dc ON c.id_compra = dc.id_compra
GROUP BY c.id_compra, c.fecha, pr.nombre, c.numero_factura;

CREATE OR REPLACE VIEW vista_reporte_diario AS
SELECT
    DATE(m.fecha_hora) AS fecha,
    p.nombre AS producto,
    p.tipo,
    SUM(CASE WHEN m.tipo_movimiento = 'entrada' THEN m.cantidad ELSE 0 END) AS total_entradas,
    SUM(CASE WHEN m.tipo_movimiento = 'salida' THEN m.cantidad ELSE 0 END) AS total_salidas,
    MAX(CASE WHEN m.tipo_movimiento = 'cierre' THEN m.cantidad END) AS conteo_fisico_cierre,
    p.cantidad_actual AS stock_sistema_actual,
    p.estado
FROM movimiento m
JOIN producto p ON m.id_producto = p.id_producto
GROUP BY DATE(m.fecha_hora), p.id_producto, p.nombre, p.tipo, p.cantidad_actual, p.estado;