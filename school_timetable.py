"""
Sistema di generazione automatica di orari scolastici settimanali.
Utilizza un approccio greedy con verifica dei vincoli.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple, Optional
from collections import defaultdict
import json


@dataclass
class TimeSlot:
    """Rappresenta uno slot orario della giornata."""
    day: str  # lunedì, martedì, ..., venerdì
    hour: int  # ora del giorno (es: 8, 9, 10, ...)
    
    def __hash__(self):
        return hash((self.day, self.hour))
    
    def __eq__(self, other):
        return self.day == other.day and self.hour == other.hour
    
    def __str__(self):
        return f"{self.day} {self.hour}:00"


@dataclass
class Teacher:
    """Rappresenta un docente con materie e disponibilità."""
    id: str
    name: str
    subjects: List[str]  # materie che può insegnare
    available_hours: int  # ore settimanali disponibili
    available_slots: Set[TimeSlot]  # slot orari disponibili
    hours_assigned: int = 0  # ore già assegnate
    
    def is_available_slot(self, slot: TimeSlot) -> bool:
        """Verifica se il docente è disponibile in questo slot."""
        return slot in self.available_slots
    
    def can_teach(self, subject: str) -> bool:
        """Verifica se il docente può insegnare questa materia."""
        return subject in self.subjects
    
    def has_capacity(self) -> bool:
        """Verifica se il docente ha ancora ore disponibili."""
        return self.hours_assigned < self.available_hours


@dataclass
class Class:
    """Rappresenta una classe scolastica."""
    id: str
    name: str


@dataclass
class Subject:
    """Rappresenta una materia con ore richieste."""
    name: str
    hours_required: int
    hours_assigned: int = 0
    
    def remaining_hours(self) -> int:
        """Restituisce le ore ancora da assegnare."""
        return self.hours_required - self.hours_assigned


@dataclass
class Lesson:
    """Rappresenta una lezione assegnata."""
    class_id: str
    subject: str
    teacher_id: str
    teacher_name: str
    time_slot: TimeSlot
    
    def __str__(self):
        return f"{self.subject} ({self.teacher_name}) - {self.time_slot}"


class TimetableGenerator:
    """Generatore di orari scolastici con verifica dei vincoli."""
    
    def __init__(self, teachers: List[Teacher], classes: List[Class],
                 class_subjects: Dict[str, List[Subject]],
                 time_slots: List[TimeSlot]):
        """
        Inizializza il generatore di orari.
        
        Args:
            teachers: Lista di docenti disponibili
            classes: Lista di classi
            class_subjects: Dict {classe_id -> [Subject]}
            time_slots: Lista di slot orari disponibili
        """
        self.teachers = {t.id: t for t in teachers}
        self.classes = {c.id: c for c in classes}
        self.class_subjects = class_subjects
        self.time_slots = time_slots
        
        # Struttura dati principale dell'orario
        # {classe_id -> {(giorno, ora) -> Lesson}}
        self.timetable: Dict[str, Dict[TimeSlot, Lesson]] = defaultdict(dict)
        
        # Tracking degli assegnamenti per docente
        # {docente_id -> [TimeSlot]}
        self.teacher_assignments: Dict[str, Set[TimeSlot]] = defaultdict(set)
    
    def generate(self) -> Dict[str, Dict[TimeSlot, Lesson]]:
        """
        Genera l'orario scolastico completo.
        
        Returns:
            Dizionario con l'orario assegnato
        """
        # Ordina le materie per ore richieste (decrescente)
        # Questo assicura che le materie con più ore vengano assegnate prima
        for class_id, subjects in self.class_subjects.items():
            subjects.sort(key=lambda s: s.hours_required, reverse=True)
            
            print(f"\n📚 Assegnazione orario per classe {self.classes[class_id].name}")
            print(f"   Materie da assegnare: {[(s.name, s.hours_required) for s in subjects]}")
            
            # Assegna le materie a questa classe
            self._assign_subjects_to_class(class_id, subjects)
        
        return self.timetable
    
    def _assign_subjects_to_class(self, class_id: str, subjects: List[Subject]) -> None:
        """
        Assegna tutte le materie di una classe agli slot disponibili.
        
        Args:
            class_id: ID della classe
            subjects: Lista di materie da assegnare
        """
        for subject in subjects:
            hours_to_assign = subject.hours_required
            
            # Prova ad assegnare le ore rimanenti della materia
            while hours_to_assign > 0:
                assigned = False
                
                # Prova ogni slot orario disponibile
                for time_slot in self.time_slots:
                    if self._can_assign_lesson(class_id, subject.name, time_slot):
                        # Trova un docente disponibile
                        teacher = self._find_available_teacher(
                            subject.name, time_slot, class_id
                        )
                        
                        if teacher:
                            # Assegna la lezione
                            self._assign_lesson(
                                class_id, subject.name, teacher, time_slot
                            )
                            subject.hours_assigned += 1
                            hours_to_assign -= 1
                            assigned = True
                            break
                
                if not assigned:
                    # Non è stato possibile assegnare questa ora
                    break
            
            if subject.hours_assigned < subject.hours_required:
                missing = subject.hours_required - subject.hours_assigned
                print(f"   ⚠️  Materia '{subject.name}': solo {subject.hours_assigned}"
                      f"/{subject.hours_required} ore assegnate ({missing} ore mancanti)")
            else:
                print(f"   ✓ Materia '{subject.name}': {subject.hours_assigned} ore assegnate")
    
    def _can_assign_lesson(self, class_id: str, subject: str,
                          time_slot: TimeSlot) -> bool:
        """
        Verifica se è possibile assegnare una lezione in questo slot.
        
        Args:
            class_id: ID della classe
            subject: Nome della materia
            time_slot: Slot orario
            
        Returns:
            True se l'assegnamento è possibile
        """
        # Verifica che la classe non abbia già una lezione in questo slot
        if time_slot in self.timetable[class_id]:
            return False
        
        return True
    
    def _find_available_teacher(self, subject: str, time_slot: TimeSlot,
                               class_id: str) -> Optional[Teacher]:
        """
        Trova un docente disponibile per insegnare una materia in un dato slot.
        
        Args:
            subject: Nome della materia
            time_slot: Slot orario richiesto
            class_id: ID della classe (per logging)
            
        Returns:
            Teacher disponibile o None se nessuno disponibile
        """
        available_teachers = []
        
        for teacher in self.teachers.values():
            # Verifica tutti i vincoli
            if not teacher.can_teach(subject):
                continue
            
            if not teacher.has_capacity():
                continue
            
            if not teacher.is_available_slot(time_slot):
                continue
            
            if time_slot in self.teacher_assignments[teacher.id]:
                continue
            
            available_teachers.append(teacher)
        
        if not available_teachers:
            return None
        
        # Scegli il docente con meno ore già assegnate (load balancing)
        return min(available_teachers, key=lambda t: t.hours_assigned)
    
    def _assign_lesson(self, class_id: str, subject: str, teacher: Teacher,
                      time_slot: TimeSlot) -> None:
        """
        Assegna una lezione all'orario e aggiorna i tracking.
        
        Args:
            class_id: ID della classe
            subject: Nome della materia
            teacher: Docente assegnato
            time_slot: Slot orario
        """
        lesson = Lesson(
            class_id=class_id,
            subject=subject,
            teacher_id=teacher.id,
            teacher_name=teacher.name,
            time_slot=time_slot
        )
        
        self.timetable[class_id][time_slot] = lesson
        self.teacher_assignments[teacher.id].add(time_slot)
        teacher.hours_assigned += 1
    
    def verify_timetable(self) -> Dict[str, List[str]]:
        """
        Verifica che l'orario generato rispetti tutti i vincoli.
        
        Returns:
            Dizionario con eventuali conflitti trovati
        """
        conflicts = defaultdict(list)
        
        # Verifica 1: Nessun docente assegnato a due lezioni nello stesso slot
        teacher_slot_assignments = defaultdict(list)
        
        for class_id, schedule in self.timetable.items():
            for time_slot, lesson in schedule.items():
                teacher_slot_assignments[lesson.teacher_id].append(time_slot)
        
        for teacher_id, slots in teacher_slot_assignments.items():
            if len(slots) != len(set(slots)):
                conflicts["docente_conflitto"].append(
                    f"Docente {self.teachers[teacher_id].name} ha conflitti di orario"
                )
        
        # Verifica 2: Nessuna classe ha due lezioni nello stesso slot
        for class_id, schedule in self.timetable.items():
            slot_count = len(schedule)
            if slot_count != len(set(schedule.keys())):
                conflicts["classe_conflitto"].append(
                    f"Classe {self.classes[class_id].name} ha conflitti di orario"
                )
        
        # Verifica 3: Ore assegnate non superano la disponibilità dei docenti
        for teacher_id, teacher in self.teachers.items():
            if teacher.hours_assigned > teacher.available_hours:
                conflicts["docente_sovraccarico"].append(
                    f"Docente {teacher.name}: {teacher.hours_assigned} ore assegnate, "
                    f"max {teacher.available_hours}"
                )
        
        # Verifica 4: Solo slot disponibili utilizzati
        for class_id, schedule in self.timetable.items():
            for time_slot, lesson in schedule.items():
                teacher = self.teachers[lesson.teacher_id]
                if not teacher.is_available_slot(time_slot):
                    conflicts["slot_non_disponibile"].append(
                        f"Docente {teacher.name} assegnato a slot non disponibile: {time_slot}"
                    )
        
        return dict(conflicts) if conflicts else {"valido": ["✓ Orario valido!"]}
    
    def print_timetable(self) -> None:
        """Stampa l'orario in formato leggibile per ogni classe."""
        print("\n" + "="*80)
        print("📅 ORARIO SCOLASTICO SETTIMANALE")
        print("="*80)
        
        days = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì"]
        hours = sorted(set(slot.hour for slot in self.time_slots))
        
        for class_id in sorted(self.timetable.keys()):
            class_name = self.classes[class_id].name
            print(f"\n{'─'*80}")
            print(f"CLASSE: {class_name}")
            print(f"{'─'*80}")
            
            # Crea matrice giorno x ora
            schedule_matrix = {}
            for day in days:
                schedule_matrix[day] = {}
                for hour in hours:
                    slot = TimeSlot(day, hour)
                    if slot in self.timetable[class_id]:
                        lesson = self.timetable[class_id][slot]
                        schedule_matrix[day][hour] = f"{lesson.subject}\n({lesson.teacher_name})"
                    else:
                        schedule_matrix[day][hour] = "─"
            
            # Stampa intestazione
            header = f"{'Ora':<6} " + " ".join(f"{day.capitalize():<18}" for day in days)
            print(header)
            print("─" * 100)
            
            # Stampa righe
            for hour in hours:
                row = f"{hour:02d}:00 "
                for day in days:
                    cell = schedule_matrix[day].get(hour, "─")
                    row += f"{cell:<18} "
                print(row)
            
            print()
    
    def print_teacher_schedule(self) -> None:
        """Stampa l'orario da prospettiva dei docenti."""
        print("\n" + "="*80)
        print("📅 ORARIO DOCENTI")
        print("="*80)
        
        for teacher_id in sorted(self.teachers.keys()):
            teacher = self.teachers[teacher_id]
            slots = sorted(self.teacher_assignments[teacher_id],
                          key=lambda s: (s.day, s.hour))
            
            print(f"\n{teacher.name} ({teacher_id})")
            print(f"  Ore assegnate: {teacher.hours_assigned}/{teacher.available_hours}")
            print(f"  Materie: {', '.join(teacher.subjects)}")
            print(f"  Lezioni:")
            
            for slot in slots:
                # Trova tutte le lezioni di questo docente in questo slot
                for class_id, schedule in self.timetable.items():
                    if slot in schedule and schedule[slot].teacher_id == teacher_id:
                        lesson = schedule[slot]
                        print(f"    • {lesson.subject} - Classe {self.classes[class_id].name} "
                              f"({slot})")


def create_demo_timetable() -> Tuple[List[Teacher], List[Class], Dict, List[TimeSlot]]:
    """
    Crea dati di esempio per una demo.
    
    Returns:
        Tuple con (docenti, classi, materie_per_classe, slot_orari)
    """
    # Definisci slot orari
    days = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì"]
    hours = [8, 9, 10, 11, 12, 13]
    time_slots = [TimeSlot(day, hour) for day in days for hour in hours]
    
    # Definisci docenti
    teachers = [
        Teacher(
            id="T001",
            name="Prof. Rossi",
            subjects=["Matematica", "Fisica"],
            available_hours=20,
            available_slots=set(time_slots)
        ),
        Teacher(
            id="T002",
            name="Prof. Bianchi",
            subjects=["Italiano", "Storia"],
            available_hours=18,
            available_slots=set(time_slots)
        ),
        Teacher(
            id="T003",
            name="Prof. Verdi",
            subjects=["Inglese", "Francese"],
            available_hours=16,
            available_slots=set(time_slots)
        ),
        Teacher(
            id="T004",
            name="Prof. Ferrari",
            subjects=["Scienze", "Biologia"],
            available_hours=16,
            available_slots=set(time_slots)
        ),
        Teacher(
            id="T005",
            name="Prof. Russo",
            subjects=["Educazione Fisica", "Matematica"],
            available_hours=14,
            available_slots=set(time_slots)
        ),
    ]
    
    # Definisci classi
    classes = [
        Class(id="C1A", name="1A"),
        Class(id="C2B", name="2B"),
        Class(id="C3C", name="3C"),
    ]
    
    # Definisci materie per classe
    class_subjects = {
        "C1A": [
            Subject("Matematica", 4),
            Subject("Italiano", 4),
            Subject("Inglese", 3),
            Subject("Scienze", 3),
            Subject("Educazione Fisica", 2),
        ],
        "C2B": [
            Subject("Matematica", 4),
            Subject("Italiano", 4),
            Subject("Inglese", 3),
            Subject("Fisica", 2),
            Subject("Educazione Fisica", 2),
        ],
        "C3C": [
            Subject("Italiano", 4),
            Subject("Historia", 3),
            Subject("Francese", 3),
            Subject("Biologia", 2),
            Subject("Educazione Fisica", 2),
        ],
    }
    
    return teachers, classes, class_subjects, time_slots


def main():
    """Funzione principale per eseguire la demo."""
    print("🎓 GENERATORE AUTOMATICO DI ORARI SCOLASTICI")
    print("="*80)
    
    # Carica dati di esempio
    teachers, classes, class_subjects, time_slots = create_demo_timetable()
    
    print(f"\n📊 Configurazione iniziale:")
    print(f"   Docenti: {len(teachers)}")
    print(f"   Classi: {len(classes)}")
    print(f"   Slot orari settimanali: {len(time_slots)}")
    
    # Genera l'orario
    generator = TimetableGenerator(teachers, classes, class_subjects, time_slots)
    timetable = generator.generate()
    
    # Stampa risultati
    generator.print_timetable()
    generator.print_teacher_schedule()
    
    # Verifica vincoli
    print("\n" + "="*80)
    print("🔍 VERIFICA VINCOLI")
    print("="*80)
    verification = generator.verify_timetable()
    
    for check_type, messages in verification.items():
        for message in messages:
            status_icon = "✓" if "valido" in check_type else "⚠️"
            print(f"{status_icon} {message}")


if __name__ == "__main__":
    main()
