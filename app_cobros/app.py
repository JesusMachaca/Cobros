from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date
import os
from sqlalchemy import func
from decimal import Decimal

# -------------------------------------------------------------
# 1. CONFIGURACIÓN DE LA APLICACIÓN Y LA BASE DE DATOS (SQLite)
# -------------------------------------------------------------
app = Flask(__name__)
app.secret_key = 'clave_secreta_para_flash_messages' 

# Configuración para usar un archivo SQLite local (db_local.sqlite)
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'db_local.sqlite')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# -------------------------------------------------------------
# 2. DEFINICIÓN DE MODELOS (Mapeo de las Tablas)
# -------------------------------------------------------------

# (Todos los modelos anteriores: Inquilino, TipoPago, TipoComprobante, EstadoPago, Pago, Comprobante, DetalleComprobante)
# [Se asume que los modelos están presentes aquí, como en la respuesta anterior.]

class Inquilino(db.Model):
    __tablename__ = 'INQUILINO'
    ID_Inquilino = db.Column(db.Integer, primary_key=True)
    Nombre = db.Column(db.String(100), nullable=False)
    Apellido = db.Column(db.String(100))
    DNI_RUC = db.Column(db.String(20), unique=True)
    Direccion = db.Column(db.String(255))
    Telefono = db.Column(db.String(20))
    Correo = db.Column(db.String(100))
    pagos = db.relationship('Pago', backref='inquilino', lazy=True)

class TipoPago(db.Model):
    __tablename__ = 'TIPO_PAGO'
    ID_TipoPago = db.Column(db.Integer, primary_key=True)
    Nombre = db.Column(db.String(100), nullable=False, unique=True)
    Descripcion = db.Column(db.String(255))

class TipoComprobante(db.Model):
    __tablename__ = 'TIPO_COMPROBANTE'
    ID_TipoComprobante = db.Column(db.Integer, primary_key=True)
    Nombre = db.Column(db.String(50), nullable=False, unique=True)
    Serie_Inicial = db.Column(db.String(4), nullable=False)

class EstadoPago(db.Model):
    __tablename__ = 'ESTADO_PAGO'
    ID_EstadoPago = db.Column(db.Integer, primary_key=True)
    Nombre = db.Column(db.String(50), nullable=False, unique=True)

# --- Modelo PAGO en app.py ---

class Pago(db.Model):
    __tablename__ = 'PAGO'
    ID_Pago = db.Column(db.Integer, primary_key=True)
    ID_Inquilino = db.Column(db.Integer, db.ForeignKey('INQUILINO.ID_Inquilino'), nullable=False)
    ID_TipoPago = db.Column(db.Integer, db.ForeignKey('TIPO_PAGO.ID_TipoPago'), nullable=False)
    ID_EstadoPago = db.Column(db.Integer, db.ForeignKey('ESTADO_PAGO.ID_EstadoPago'), nullable=False)
    Monto_Total = db.Column(db.Numeric(10, 2), nullable=False)
    Fecha_Emision = db.Column(db.Date, nullable=False)
    Fecha_Vencimiento = db.Column(db.Date)
    #comprobantes = db.relationship('Comprobante', backref='pago', lazy=True)
    tipopago = db.relationship('TipoPago')
    estadopago = db.relationship('EstadoPago')
    Monto_Pagado = db.Column(db.Numeric(10, 2), default=0.00, nullable=False) 
    Monto_Total = db.Column(db.Numeric(10, 2), nullable=False)
    Fecha_Emision = db.Column(db.Date, nullable=False)
    Fecha_Vencimiento = db.Column(db.Date)

class Comprobante(db.Model):
    __tablename__ = 'COMPROBANTE'
    ID_Comprobante = db.Column(db.Integer, primary_key=True)
    ID_Pago = db.Column(db.Integer, db.ForeignKey('PAGO.ID_Pago'), nullable=False)
    ID_TipoComprobante = db.Column(db.Integer, db.ForeignKey('TIPO_COMPROBANTE.ID_TipoComprobante'), nullable=False)
    Numero_Comprobante = db.Column(db.String(20), nullable=False, unique=True)
    Fecha_Emision = db.Column(db.DateTime, nullable=False, default=datetime.now)
    Monto_Pagado = db.Column(db.Numeric(10, 2), nullable=False)
    pago = db.relationship('Pago', backref='comprobantes', lazy=True)
     # 💡 RELACIÓN NECESARIA:
    tipocomprobante = db.relationship('TipoComprobante')

class DetalleComprobante(db.Model):
    __tablename__ = 'DETALLE_COMPROBANTE'
    ID_DetalleComp = db.Column(db.Integer, primary_key=True)
    ID_Comprobante = db.Column(db.Integer, db.ForeignKey('COMPROBANTE.ID_Comprobante'), nullable=False)
    ID_TipoPago = db.Column(db.Integer, db.ForeignKey('TIPO_PAGO.ID_TipoPago'), nullable=False)
    Monto_Item = db.Column(db.Numeric(10, 2), nullable=False)


# -------------------------------------------------------------
# 3. RUTAS DE LA APLICACIÓN
# -------------------------------------------------------------

@app.route('/')
def index():
    # ... Lógica de Balance (misma que antes) ...
    estado_pendiente = EstadoPago.query.filter_by(Nombre='Pendiente').first()
    estado_pagado = EstadoPago.query.filter_by(Nombre='Pagado').first()

    total_pendiente = 0.0
    recibos_pendientes = 0
    total_pagado_mes = 0.0
    
    hoy = date.today()
    primer_dia_mes = hoy.replace(day=1)

    if estado_pendiente:
        pendientes = Pago.query.filter_by(ID_EstadoPago=estado_pendiente.ID_EstadoPago).all()
        recibos_pendientes = len(pendientes)
        total_pendiente = sum(pago.Monto_Total for pago in pendientes)

    if estado_pagado:
        pagos_mes = Pago.query.filter(
            Pago.ID_EstadoPago == estado_pagado.ID_EstadoPago,
            Pago.Fecha_Emision >= primer_dia_mes
        ).all()
        total_pagado_mes = sum(pago.Monto_Total for pago in pagos_mes)
        
    balance_data = {
        'total_pendiente': total_pendiente,
        'total_pagado_mes': total_pagado_mes,
        'recibos_pendientes': recibos_pendientes
    }
    return render_template('index.html', balance=balance_data)

@app.route('/cobrar', methods=['GET', 'POST'])

def cobrar():
    # El GET debe cargar solo los pagos pendientes
    pagos_pendientes_query = db.session.query(Pago).join(Inquilino).join(TipoPago).filter(
        EstadoPago.Nombre.in_(['Pendiente', 'Vencido'])
    ).order_by(Pago.Fecha_Vencimiento.asc()).all()

    if request.method == 'POST':
        # 1. Recoger datos del formulario
        pago_id = request.form.get('pago_id') # 💡 ID del pago pendiente a actualizar
        monto_abonado = request.form.get('monto_abonado') # 💡 Monto que el inquilino paga ahora
        fecha_pago_str = request.form.get('fecha_pago')
        
        if not all([pago_id, monto_abonado, fecha_pago_str]):
            flash('Error: Faltan datos obligatorios para registrar el abono.', 'error')
            return redirect(url_for('cobrar'))

        try:
            pago_a_actualizar = Pago.query.get(pago_id)
            monto_abonado_f = Decimal(monto_abonado)
            fecha_pago = datetime.strptime(fecha_pago_str, '%Y-%m-%d').date()
            estado_pagado = EstadoPago.query.filter_by(Nombre='Pagado').first()

            if not pago_a_actualizar:
                flash('Error: El pago seleccionado no existe.', 'error')
                return redirect(url_for('cobrar'))

            # 2. Actualizar el pago
            monto_nuevo_pagado = pago_a_actualizar.Monto_Pagado + monto_abonado_f
            
            pago_a_actualizar.Monto_Pagado = monto_nuevo_pagado
            
            # 3. Determinar el estado final
            if monto_nuevo_pagado >= pago_a_actualizar.Monto_Total:
                pago_a_actualizar.ID_EstadoPago = estado_pagado.ID_EstadoPago
                pago_a_actualizar.Fecha_Emision = fecha_pago
                flash_msg = f'Pago completo de S/{pago_a_actualizar.Monto_Total:.2f} registrado. Estado: PAGADO.'
            else:
                flash_msg = f'Abono de S/{monto_abonado_f:.2f} registrado. Pendiente: S/{(pago_a_actualizar.Monto_Total - monto_nuevo_pagado):.2f}'

            db.session.add(pago_a_actualizar)
            db.session.flush()

            # 4. Crear el registro de COMPROBANTE para este ABONO
            tipo_comprobante_boleta = TipoComprobante.query.filter_by(Nombre='Boleta de Venta').first()
            count = Comprobante.query.filter(
                Comprobante.ID_TipoComprobante == tipo_comprobante_boleta.ID_TipoComprobante
            ).count()
            
            num_comprobante = f"{tipo_comprobante_boleta.Serie_Inicial}-{str(count + 1).zfill(6)}"

            nuevo_comprobante = Comprobante(
                ID_Pago=pago_a_actualizar.ID_Pago,
                ID_TipoComprobante=tipo_comprobante_boleta.ID_TipoComprobante,
                Numero_Comprobante=num_comprobante,
                Monto_Pagado=monto_abonado_f # Solo el monto de este abono
            )
            db.session.add(nuevo_comprobante)
            db.session.flush() 
            
            # 5. Crear Detalle
            nuevo_detalle = DetalleComprobante(
                ID_Comprobante=nuevo_comprobante.ID_Comprobante,
                ID_TipoPago=pago_a_actualizar.ID_TipoPago,
                Monto_Item=monto_abonado_f
            )
            db.session.add(nuevo_detalle)
            
            db.session.commit()
            flash(flash_msg, 'success')
            return redirect(url_for('listado_pagos'))

        except Exception as e:
            db.session.rollback()
            print(f"Error al procesar el cobro/abono: {e}") 
            flash(f'Ocurrió un error en la base de datos.', 'error')

    # 6. GET request
    fecha_hoy = date.today().strftime('%Y-%m-%d')
    
    return render_template('cobrar.html', 
                           pagos_pendientes=pagos_pendientes_query, 
                           fecha_hoy=fecha_hoy
                          )

    # Mostrar el formulario (Método GET)
    inquilinos = Inquilino.query.order_by(Inquilino.Apellido).all()
    tipos_pago = TipoPago.query.order_by(TipoPago.Nombre).all()
    
    fecha_hoy = date.today().strftime('%Y-%m-%d')
    
    return render_template('cobrar.html', 
                           inquilinos=inquilinos, 
                           tipos_pago=tipos_pago,
                           fecha_hoy=fecha_hoy # Variable corregida
                          )


@app.route('/crear-obligaciones', methods=['GET', 'POST'])
def crear_obligaciones():
    """Ruta para que el admin cree obligaciones de pago (Pendientes) a todos los inquilinos."""
    tipos_pago = TipoPago.query.all()
    
    if request.method == 'POST':
        tipo_pago_id = request.form.get('tipo_pago_id')
        monto = request.form.get('monto')
        fecha_vencimiento_str = request.form.get('fecha_vencimiento')
        
        if not all([tipo_pago_id, monto, fecha_vencimiento_str]):
            flash('Error: Faltan datos para crear la obligación.', 'error')
            return redirect(url_for('crear_obligaciones'))

        try:
            monto_f = float(monto)
            fecha_vencimiento = datetime.strptime(fecha_vencimiento_str, '%Y-%m-%d').date()
            fecha_emision = date.today()
            estado_pendiente = EstadoPago.query.filter_by(Nombre='Pendiente').first()
            inquilinos = Inquilino.query.all()
            
            if not estado_pendiente:
                flash('Error: El estado "Pendiente" no existe.', 'error')
                return redirect(url_for('crear_obligaciones'))
            
            nuevas_obligaciones = []
            for inquilino in inquilinos:
                nueva_obligacion = Pago(
                    ID_Inquilino=inquilino.ID_Inquilino,
                    ID_TipoPago=tipo_pago_id,
                    ID_EstadoPago=estado_pendiente.ID_EstadoPago,
                    Monto_Total=monto_f,
                    Monto_Pagado=0.00, # 💡 Asegurar que inicie en cero
                    Fecha_Emision=fecha_emision,
                    Fecha_Vencimiento=fecha_vencimiento
                )
                nuevas_obligaciones.append(nueva_obligacion)
            
            db.session.add_all(nuevas_obligaciones)
            db.session.commit()
            
            flash(f'{len(nuevas_obligaciones)} obligaciones pendientes de S/{monto_f:.2f} creadas con éxito.', 'success')
            return redirect(url_for('listado_pagos'))

        except Exception as e:
            db.session.rollback()
            flash(f'Ocurrió un error al crear las obligaciones: {e}', 'error')
            print(f"Error: {e}")
            
    # GET request: calcular una fecha de vencimiento por defecto (ej. 15 del mes siguiente)
    hoy = date.today()
    mes_siguiente = hoy.replace(day=1)
    if hoy.month == 12:
        mes_siguiente = mes_siguiente.replace(year=hoy.year + 1, month=1)
    else:
        mes_siguiente = mes_siguiente.replace(month=hoy.month + 1)
        
    fecha_vencimiento_default = mes_siguiente.replace(day=15).strftime('%Y-%m-%d')
    return render_template('crear_obligaciones.html', 
                           tipos_pago=tipos_pago, 
                           fecha_vencimiento_default=fecha_vencimiento_default)

@app.route('/listado-pagos')
def listado_pagos():
    # ... (obtener filtros de estado, id_pendiente, id_pagado - sin cambios) ...
    filtro_estado = request.args.get('estado')
    estado_pendiente = EstadoPago.query.filter_by(Nombre='Pendiente').first()
    estado_pagado = EstadoPago.query.filter_by(Nombre='Pagado').first()
    id_pendiente = estado_pendiente.ID_EstadoPago if estado_pendiente else None
    id_pagado = estado_pagado.ID_EstadoPago if estado_pagado else None

    # 2. Definir la consulta base
    query = Pago.query
    
    # 3. Aplicar filtros de estado
    if filtro_estado == 'Pendiente' and id_pendiente:
        # Se incluye también los pagos Parciales (donde Monto_Pagado < Monto_Total)
        query = query.filter(Pago.ID_EstadoPago != id_pagado)
        
    elif filtro_estado == 'Pagado' and id_pagado:
        query = query.filter(Pago.ID_EstadoPago == id_pagado)

    # 4. Aplicar orden (Pendientes/Parciales primero)
    pagos = query.order_by(Pago.ID_EstadoPago.asc(), Pago.Fecha_Vencimiento.asc()).all()

    # 5. Preparar datos para el template
    listado_completo = []
    
    for pago in pagos:
        saldo_pendiente = pago.Monto_Total - pago.Monto_Pagado

        # 💡 LÓGICA PARA OBTENER EL ÚLTIMO COMPROBANTE
        ultimo_comprobante = Comprobante.query.filter_by(ID_Pago=pago.ID_Pago).order_by(Comprobante.Fecha_Emision.desc()).first()
        ultimo_comprobante_id = ultimo_comprobante.ID_Comprobante if ultimo_comprobante else 0        

        # 💡 Lógica de Color (Semaforo)
        if saldo_pendiente <= 0:
            color_class = 'table-success' # Verde: Completamente pagado
            estado_display = "✅ PAGADO"
        elif saldo_pendiente < pago.Monto_Total:
            color_class = 'table-warning' # Amarillo: Pago Parcial
            estado_display = f"🟡 PARCIAL (Falta S/{saldo_pendiente:.2f})"
        else:
            color_class = 'table-danger' # Rojo: Nada o casi nada pagado
            estado_display = f"🔴 PENDIENTE (S/{saldo_pendiente:.2f})"

        listado_completo.append({
            'id': pago.ID_Pago,
            'inquilino': f"{pago.inquilino.Nombre} {pago.inquilino.Apellido}",
            'concepto': pago.tipopago.Nombre,
            'monto_total': pago.Monto_Total,
            'monto_pagado': pago.Monto_Pagado,
            'saldo_pendiente': saldo_pendiente,
            'fecha_vencimiento': pago.Fecha_Vencimiento.strftime('%Y-%m-%d'),
            'estado_display': estado_display,
            'color_class': color_class,
            'ultimo_comprobante_id': ultimo_comprobante_id # 💡 NUEVO CAMPO
        })

    return render_template('listado_pagos.html', 
                           pagos=listado_completo, 
                           filtro_activo=filtro_estado if filtro_estado else 'Todos',
                           id_pendiente=id_pendiente,
                           id_pagado=id_pagado) # Pasamos el ID pagado para el filtro

@app.route('/comprobante/<int:comprobante_id>')
def ver_comprobante(comprobante_id):
    """Muestra el comprobante detallado listo para imprimir/descargar como PDF."""
    
    # Obtener el Comprobante por ID
    comprobante = Comprobante.query.get(comprobante_id)
    
    if not comprobante:
        flash('Error: Comprobante no encontrado.', 'error')
        return redirect(url_for('listado_pagos'))

    # Obtener información relacionada: Pago, Tipo de Pago, Inquilino
    pago = comprobante.pago
    inquilino = pago.inquilino
    tipo_pago = pago.tipopago
    tipo_comprobante = comprobante.tipocomprobante # Asume que tienes esta relación en Comprobante
    
    # 💡 FALTA RELACIÓN: Asegúrate de que Comprobante tenga su relación a TipoComprobante
    # Si no la tienes, añádela al modelo Comprobante:
    # class Comprobante(db.Model):
    #     ...
    #     tipocomprobante = db.relationship('TipoComprobante')
    
    # Preparar los datos para el template
    comprobante_data = {
        'numero': comprobante.Numero_Comprobante,
        'fecha_emision': comprobante.Fecha_Emision.strftime('%d/%m/%Y %H:%M:%S'),
        'monto_pagado': "{:,.2f}".format(comprobante.Monto_Pagado),
        'tipo_comprobante': tipo_comprobante.Nombre,
        'inquilino_nombre': f"{inquilino.Nombre} {inquilino.Apellido}",
        'inquilino_dni': inquilino.DNI_RUC,
        'concepto': tipo_pago.Nombre,
        'monto_total_deuda': "{:,.2f}".format(pago.Monto_Total),
        'saldo_pendiente': "{:,.2f}".format(pago.Monto_Total - pago.Monto_Pagado)
    }

    return render_template('comprobante.html', data=comprobante_data)

# -------------------------------------------------------------
# 4. INICIALIZACIÓN Y DATOS DE PRUEBA (SEEDING)
# -------------------------------------------------------------

def initialize_database():
    """Crea las tablas y precarga datos iniciales (Seed Data)."""
    
    # 💡 Usar el contexto de la aplicación para operaciones de DB
    with app.app_context():
        # 1. Crear el esquema de la base de datos (tablas)
        print("Creando o actualizando el esquema de la base de datos...")
        db.create_all() 
        
        # 2. Precarga de datos (Seed Data)
        print("Verificando y precargando datos iniciales...")
        
        try:
            # Estado de Pago
            if not EstadoPago.query.first():
                db.session.add_all([
                    EstadoPago(Nombre='Pendiente'), 
                    EstadoPago(Nombre='Pagado'), 
                    EstadoPago(Nombre='Vencido')
                ])
                db.session.commit()
                print("- Estados de pago cargados.")
                
            # Tipos de Comprobante
            if not TipoComprobante.query.first():
                db.session.add_all([
                    TipoComprobante(Nombre='Boleta de Venta', Serie_Inicial='B001'), 
                    TipoComprobante(Nombre='Factura', Serie_Inicial='F001'), 
                    TipoComprobante(Nombre='Recibo', Serie_Inicial='R001')
                ])
                db.session.commit()
                print("- Tipos de comprobante cargados.")
                
            # Tipos de Pago
            if not TipoPago.query.first():
                db.session.add_all([
                    TipoPago(Nombre='Alquiler Mensual'), 
                    TipoPago(Nombre='Suministro de Agua'), 
                    TipoPago(Nombre='Suministro de Luz'),
                    TipoPago(Nombre='Mantenimiento')
                ])
                db.session.commit()
                print("- Tipos de pago cargados.")

            # Inquilinos
            if not Inquilino.query.first():
                db.session.add_all([
                    Inquilino(Nombre='Juan', Apellido='Pérez', DNI_RUC='12345678', Direccion='Av. Sol 101'), 
                    Inquilino(Nombre='María', Apellido='García', DNI_RUC='87654321', Direccion='Calle Luna 205')
                ])
                db.session.commit()
                print("- Inquilinos cargados.")
                
            # Ejemplo de un Pago Pendiente
            if not Pago.query.first():
                juan = Inquilino.query.filter_by(Nombre='Juan').first()
                alquiler = TipoPago.query.filter_by(Nombre='Alquiler Mensual').first()
                pendiente = EstadoPago.query.filter_by(Nombre='Pendiente').first()

                if juan and alquiler and pendiente:
                    pago_pendiente = Pago(
                        ID_Inquilino=juan.ID_Inquilino,
                        ID_TipoPago=alquiler.ID_TipoPago,
                        ID_EstadoPago=pendiente.ID_EstadoPago,
                        Monto_Total=1500.00,
                        # Usamos la fecha de hoy para la prueba
                        Fecha_Emision=date.today(), 
                        Fecha_Vencimiento=date.today() 
                    )
                    db.session.add(pago_pendiente)
                    db.session.commit()
                    print("- Pago pendiente de prueba agregado.")
                    
            print("Inicialización de la base de datos completada.")
            
        except Exception as e:
            db.session.rollback()
            print(f"ERROR al inicializar la base de datos: {e}")


if __name__ == '__main__':
    initialize_database()
    app.run(debug=True)