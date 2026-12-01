import customtkinter as ctk
from tkinter import messagebox
import logic
from logic import ErrorNegocio


class VentanaAuth(ctk.CTkToplevel):
  """Ventana modal de Inicio de Sesión / Registro.
  Roles soportados:
    - PROGRAMADOR: acceso completo sin restricciones
    - ADMINISTRADOR: gestión operativa, inventario, compras, reportes y usuarios
    - VENDEDOR: mostrador/despacho, ventas, consulta de catálogo
    - VISITANTE: solo lectura (sin crear, editar, borrar ni despachar)
  """

  def __init__(self, parent, on_login_success):
    super().__init__(parent)
    self.on_login_success = on_login_success
    self.sesion_completada = False

    self.title("Acceso al Sistema - Inicio de Sesión / Registro")
    self.geometry("460x500")
    self.resizable(False, False)

    self.grab_set()
    self.protocol("WM_DELETE_WINDOW", self._al_cerrar)

    ctk.CTkLabel(
        self, text="🔐 Control de Acceso", font=("Arial", 20, "bold")
    ).pack(pady=(18, 4))

    self.lbl_aviso_inicial = ctk.CTkLabel(
        self,
        text="Inicia sesión o registra una cuenta para continuar.",
        font=("Arial", 11),
        text_color="gray",
        wraplength=410,
    )
    self.lbl_aviso_inicial.pack(pady=(0, 10))

    self.tabs = ctk.CTkTabview(self, width=420, height=390)
    self.tabs.pack(padx=20, pady=5)

    self.tab_login = self.tabs.add("Iniciar Sesión")
    self.tab_registro = self.tabs.add("Registrar Cuenta")

    self._construir_login()
    self._construir_registro()

    if not logic.hay_usuarios_registrados():
      self.lbl_aviso_inicial.configure(
          text="Primer arranque detectado: registra la cuenta inicial (quedará como PROGRAMADOR)."
      )
      self.tabs.set("Registrar Cuenta")
    else:
      self.tabs.set("Iniciar Sesión")

  def _al_cerrar(self):
    if not self.sesion_completada:
      self.master.destroy()

  def _construir_login(self):
    ctk.CTkLabel(self.tab_login, text="Usuario:").pack(anchor="w", padx=20, pady=(16, 2))
    self.entry_login_user = ctk.CTkEntry(
        self.tab_login, width=350, placeholder_text="Ej: admin"
    )
    self.entry_login_user.pack(padx=20, pady=4)

    ctk.CTkLabel(self.tab_login, text="Contraseña:").pack(anchor="w", padx=20, pady=(10, 2))
    self.entry_login_pass = ctk.CTkEntry(
        self.tab_login, width=350, show="*", placeholder_text="********"
    )
    self.entry_login_pass.pack(padx=20, pady=4)
    self.entry_login_pass.bind("<Return>", lambda _e: self._iniciar_sesion())

    ctk.CTkButton(
        self.tab_login,
        text="Entrar al Sistema",
        fg_color="#1f6aa5",
        height=38,
        font=("Arial", 13, "bold"),
        command=self._iniciar_sesion,
    ).pack(fill="x", padx=20, pady=(22, 8))

    ctk.CTkButton(
        self.tab_login,
        text="Entrar como Visitante (Solo Lectura)",
        fg_color="gray",
        height=34,
        command=self._entrar_como_visitante,
    ).pack(fill="x", padx=20, pady=4)

  def _construir_registro(self):
    ctk.CTkLabel(self.tab_registro, text="Nombre Completo:").pack(
        anchor="w", padx=20, pady=(10, 2)
    )
    self.entry_reg_nombre = ctk.CTkEntry(
        self.tab_registro, width=350, placeholder_text="Ej: Diego"
    )
    self.entry_reg_nombre.pack(padx=20, pady=3)

    ctk.CTkLabel(self.tab_registro, text="Usuario (login):").pack(
        anchor="w", padx=20, pady=(8, 2)
    )
    self.entry_reg_user = ctk.CTkEntry(
        self.tab_registro, width=350, placeholder_text="Ej: diego_dev"
    )
    self.entry_reg_user.pack(padx=20, pady=3)

    ctk.CTkLabel(self.tab_registro, text="Contraseña:").pack(
        anchor="w", padx=20, pady=(8, 2)
    )
    self.entry_reg_pass = ctk.CTkEntry(
        self.tab_registro, width=350, show="*", placeholder_text="Mínimo 4 caracteres"
    )
    self.entry_reg_pass.pack(padx=20, pady=3)

    ctk.CTkLabel(self.tab_registro, text="Rol solicitado:").pack(
        anchor="w", padx=20, pady=(8, 2)
    )
    self.combo_reg_rol = ctk.CTkComboBox(
        self.tab_registro,
        values=list(logic.ROLES_REGISTRO_PUBLICO),
        width=350,
    )
    self.combo_reg_rol.pack(padx=20, pady=3)
    self.combo_reg_rol.set(
        "PROGRAMADOR" if not logic.hay_usuarios_registrados() else "VENDEDOR"
    )

    ctk.CTkButton(
        self.tab_registro,
        text="Registrar y Continuar",
        fg_color="green",
        height=38,
        font=("Arial", 13, "bold"),
        command=self._registrar_cuenta,
    ).pack(fill="x", padx=20, pady=(16, 6))

  def _iniciar_sesion(self):
    try:
      usuario = logic.autenticar_usuario(
          self.entry_login_user.get(), self.entry_login_pass.get()
      )
      self.sesion_completada = True
      self.grab_release()
      self.destroy()
      self.on_login_success(usuario)
    except ErrorNegocio as e:
      messagebox.showerror("Acceso denegado", str(e), parent=self)
    except Exception as e:
      messagebox.showerror("Error", f"No se pudo iniciar sesión: {e}", parent=self)

  def _entrar_como_visitante(self):
    usuario = {
        "id": None,
        "username": "visitante",
        "nombre_completo": "Modo Visitante (Solo Lectura)",
        "rol": "VISITANTE",
    }
    self.sesion_completada = True
    self.grab_release()
    self.destroy()
    self.on_login_success(usuario)

  def _registrar_cuenta(self):
    try:
      rol_elegido = None
      if logic.hay_usuarios_registrados():
        rol_elegido = self.combo_reg_rol.get()
      usuario = logic.registrar_usuario(
          username=self.entry_reg_user.get(),
          nombre_completo=self.entry_reg_nombre.get(),
          password=self.entry_reg_pass.get(),
          rol=rol_elegido,
      )
      messagebox.showinfo(
          "Cuenta registrada",
          f"Usuario '{usuario['username']}' creado con rol {usuario['rol']}.",
          parent=self,
      )
      self.sesion_completada = True
      self.grab_release()
      self.destroy()
      self.on_login_success(usuario)
    except ErrorNegocio as e:
      messagebox.showerror("Validación", str(e), parent=self)
    except Exception as e:
      messagebox.showerror("Error", f"No se pudo registrar la cuenta: {e}", parent=self)
