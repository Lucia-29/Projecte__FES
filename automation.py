class Automation:
    def __init__(self, auto_id="AUTO1", nom="Control Intel·ligent SmartEcoHome",
                 descripcio="Regles automàtiques d'eficiència i seguretat"):
        self.id = auto_id
        self.nom = nom
        self.descripcio = descripcio
        self.activa = True
        self.mode_eco = False
        self.mode_alarma = False
        self.temp_objectiu = 21.0
        self.lluminositat_minima = 40.0
        self.humitat_maxima = 75.0
        self.registre_accions = []

    def activar_mode_eco(self, actiu=True):
        self.mode_eco = actiu
        self.temp_objectiu = 19.5 if actiu else 21.0
        self.registrar_accio(f"Mode ECO {'ACTIVAT' if actiu else 'DESACTIVAT'} (T objectiu: {self.temp_objectiu} °C)")

    def activar_mode_alarma(self, actiu=True):
        self.mode_alarma = actiu
        self.registrar_accio(f"Mode Alarma / Casa Buida {'ACTIVAT' if actiu else 'DESACTIVAT'}")

    def desactivar_automatitzacio(self):
        self.activa = False
        self.registrar_accio("Automatització desactivada.")

    def registrar_accio(self, missatge):
        self.registre_accions.append(missatge)

    def avaluar_condicions(self, habitacions):
        alertes = []
        if not self.activa:
            return alertes

        for hab in habitacions:
            s_pres = hab.obtenir_sensor_per_tipus("presencia")
            s_temp = hab.obtenir_sensor_per_tipus("temperatura")
            s_llum = hab.obtenir_sensor_per_tipus("lluminositat")
            s_hum = hab.obtenir_sensor_per_tipus("humitat")

            # Comprovació d'avaries de sensors
            for s in hab.consultar_sensors():
                if not s.comprovar_estat():
                    alertes.append(f"ALERTA AVARIA: Sensor {s.id} ({s.tipus}) a {hab.nom} no respon.")

            presencia = s_pres.llegir_dada() if (s_pres and s_pres.comprovar_estat()) else None

            # Mode Alarma / Casa Buida
            if self.mode_alarma and presencia == 1:
                alertes.append(f"ALERTA SEGURETAT: Presència detectada a {hab.nom} amb el Mode Alarma activat!")

            for dev in hab.consultar_dispositius():
                # 1. Il·luminació
                if dev.tipus == "llum":
                    if self.mode_alarma or presencia == 0:
                        if dev.estat:
                            dev.apagar()
                            self.registrar_accio(f"Apagat {dev.nom} (sense presència / alarma).")
                    elif presencia == 1 and s_llum and s_llum.comprovar_estat():
                        if s_llum.valor < self.lluminositat_minima:
                            if not dev.estat:
                                dev.encendre()
                                self.registrar_accio(f"Encès {dev.nom} (lluminositat baixa: {s_llum.valor}%).")
                        elif dev.estat:
                            dev.apagar()
                            self.registrar_accio(f"Apagat {dev.nom} (prou llum natural: {s_llum.valor}%).")

                # 2. Climatització (Aerotèrmia)
                elif dev.tipus == "climatitzacio" and s_temp and s_temp.comprovar_estat():
                    if self.mode_alarma or presencia == 0:
                        if dev.estat:
                            dev.apagar()
                            self.registrar_accio(f"Apagat {dev.nom} (reducció tèrmica per absència).")
                    elif s_temp.valor < self.temp_objectiu:
                        if not dev.estat:
                            dev.encendre()
                            self.registrar_accio(f"Encès {dev.nom} ({s_temp.valor}°C < {self.temp_objectiu}°C).")
                    else:
                        if dev.estat:
                            dev.apagar()
                            self.registrar_accio(f"Apagat {dev.nom} (temperatura assolida: {s_temp.valor}°C).")

                # 3. Extractor del bany (humitat > 75%)
                elif dev.tipus == "ventilador" and s_hum and s_hum.comprovar_estat():
                    if s_hum.valor > self.humitat_maxima:
                        if not dev.estat:
                            dev.encendre()
                            self.registrar_accio(f"Encès {dev.nom} (humitat alta: {s_hum.valor}%).")
                    elif dev.estat:
                        dev.apagar()
                        self.registrar_accio(f"Apagat {dev.nom} (humitat normalitzada: {s_hum.valor}%).")

                # 4. Electrodomèstics perillosos (inducció)
                elif dev.tipus == "perillos" and dev.estat and (presencia == 0 or self.mode_alarma):
                    alertes.append(f"ALERTA PERILL: {dev.nom} a {hab.nom} està ENCESA sense supervisió!")

                # 5. Consum fantasma / standby
                elif dev.tipus == "standby" and dev.estat and (self.mode_eco or self.mode_alarma):
                    dev.apagar()
                    self.registrar_accio(f"Apagat {dev.nom} per eliminar consum fantasma.")

        return alertes