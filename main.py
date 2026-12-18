import json
import math
from sensors import Sensor
from devices import Device
from rooms import Room
from automation import Automation
from energy_manager import EnergyManager
from database import Database
from estadistiques import Estadistiques


def carregar_casa(ruta_json="casa.json"):
    with open(ruta_json, "r", encoding="utf-8") as f:
        dades = json.load(f)

    habitacions = []
    for h in dades["habitacions"]:
        room = Room(h["id"], h["nom"])
        for s in h["sensors"]:
            room.afegir_sensor(Sensor(s["id"], s["tipus"], s["valor"], s["unitat"], h["nom"]))
        for d in h["dispositius"]:
            room.afegir_dispositiu(Device(d["id"], d["nom"], d["tipus"], d["potencia"], h["nom"], d["estat"], d["essencial"]))
        habitacions.append(room)

    gestor = EnergyManager(
        preu_kwh=dades["preu_kwh"],
        plaques_kw=dades["plaques_kw"],
        bateria_capacitat_kwh=dades["bateria_capacitat_kwh"],
        bateria_soc_kwh=dades["bateria_soc_inicial_kwh"]
    )
    return habitacions, gestor


def simular_ambient(hora, habitacions):
    """Simula radiació solar i temperatura exterior segons l'hora del dia (0-23)."""
    h_dia = hora % 24
    if 7 <= h_dia <= 19:
        radiacio = round(900 * math.sin(math.pi * (h_dia - 7) / 12), 1)
    else:
        radiacio = 0.0
    temp_ext = round(14 + 6 * math.sin(math.pi * (h_dia - 8) / 12), 1)

    for hab in habitacions:
        s_rad = hab.obtenir_sensor_per_tipus("radiacio_solar")
        if s_rad and s_rad.comprovar_estat():
            s_rad.actualitzar_valor(radiacio)
        if hab.id == "H5":
            s_temp = hab.obtenir_sensor_per_tipus("temperatura")
            if s_temp and s_temp.comprovar_estat():
                s_temp.actualitzar_valor(temp_ext)
    return radiacio, temp_ext


def buscar_sensor(habitacions, sensor_id):
    for hab in habitacions:
        for s in hab.consultar_sensors():
            if s.id.upper() == sensor_id.upper():
                return s
    return None


def buscar_dispositiu(habitacions, dev_id):
    for hab in habitacions:
        for d in hab.consultar_dispositius():
            if d.id.upper() == dev_id.upper():
                return d
    return None


def menu():
    print("\n================ SMART ECO HOME ================")
    print("1. Veure estat de l'habitatge")
    print("2. Avançar 1 hora (simulació + automatització + balanç)")
    print("3. Modificar valor d'un sensor")
    print("4. Encendre / Apagar dispositiu manualment")
    print("5. Activar / Desactivar Mode ECO")
    print("6. Activar / Desactivar Mode Alarma / Casa Buida")
    print("7. Veure estadístiques i resum acumulat")
    print("0. Sortir")
    return input("Tria una opció: ").strip()


def main():
    try:
        habitacions, gestor = carregar_casa("casa.json")
    except (FileNotFoundError, json.JSONDecodeError, KeyError) as e:
        print(f"Error carregant casa.json: {e}")
        return

    auto = Automation()
    db = Database()
    db.connectar()
    db.crear_taules()
    hora = 8

    try:
        while True:
            print(f"\n[Hora actual: {hora % 24:02d}:00 | ECO: {'ON' if auto.mode_eco else 'OFF'} | Alarma: {'ON' if auto.mode_alarma else 'OFF'}]")
            opcio = menu()

            if opcio == "1":
                for hab in habitacions:
                    hab.mostrar_informacio()

            elif opcio == "2":
                rad, t_ext = simular_ambient(hora, habitacions)
                auto.registre_accions.clear()
                alertes = auto.avaluar_condicions(habitacions)
                balanc = gestor.executar_balanc(habitacions, rad, hores=1.0)
                db.insertar_registre(hora % 24, balanc, alertes)

                print(f"\n--- Simulació hora {hora % 24:02d}:00 (Radiació: {rad} W/m² | Temp ext: {t_ext} °C) ---")
                if auto.registre_accions:
                    print("Accions automàtiques:")
                    for acc in auto.registre_accions:
                        print(f"  * {acc}")
                if alertes:
                    print("ALERTES:")
                    for al in alertes:
                        print(f"  ! {al}")
                print(
                    f"Balanç: Consum={balanc['consum_kwh']} kWh | Solar={balanc['generacio_kwh']} kWh | "
                    f"Bateria={balanc['bateria_soc_pct']}% | Xarxa={balanc['xarxa_kwh']} kWh | "
                    f"Cost={balanc['cost_eur']} € | Estalvi={balanc['estalvi_pct']}%"
                )
                hora += 1

            elif opcio == "3":
                sid = input("ID del sensor (ex: S2, S10): ").strip()
                sensor = buscar_sensor(habitacions, sid)
                if not sensor:
                    print("Sensor no trobat.")
                    continue
                nou = input(f"Nou valor per a {sensor.id} ({sensor.tipus}, {sensor.unitat}): ").strip()
                try:
                    sensor.actualitzar_valor(nou)
                    print("Sensor actualitzat correctament.")
                except ValueError as e:
                    print(f"Error: {e}")

            elif opcio == "4":
                did = input("ID del dispositiu (ex: D1, D5): ").strip()
                dev = buscar_dispositiu(habitacions, did)
                if not dev:
                    print("Dispositiu no trobat.")
                    continue
                accio = input("Vols (E)ncendre o (A)pagar? ").strip().upper()
                if accio == "E":
                    dev.encendre()
                    print(f"{dev.nom} ENCÈS.")
                elif accio == "A":
                    if dev.essencial:
                        print(f"{dev.nom} és essencial i no es pot apagar.")
                    else:
                        dev.apagar()
                        print(f"{dev.nom} APAGAT.")
                else:
                    print("Opció no vàlida.")

            elif opcio == "5":
                auto.activar_mode_eco(not auto.mode_eco)
                print(auto.registre_accions[-1])

            elif opcio == "6":
                auto.activar_mode_alarma(not auto.mode_alarma)
                print(auto.registre_accions[-1])

            elif opcio == "7":
                est = Estadistiques(db.buscar_registres())
                print(est.generar_informe(habitacions))

            elif opcio == "0":
                print("Fins aviat! Dades guardades a smartecohome.db i registre_consum.csv.")
                break
            else:
                print("Opció no reconeguda. Introdueix un número del 0 al 7.")
    finally:
        db.tancar_connexio()


if __name__ == "__main__":
    main()