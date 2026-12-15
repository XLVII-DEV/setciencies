# Datensicherung und die 3-2-1-Regel

Die 3-2-1-Regel verlangt drei Kopien der Daten auf zwei verschiedenen Speichertypen, davon eine Kopie außer Haus.

Eine inkrementelle Sicherung speichert nur, was sich seit der letzten Sicherung beliebiger Art geändert hat.

Eine differenzielle Sicherung speichert alles, was sich seit der letzten Vollsicherung geändert hat.

Zum Wiederherstellen inkrementeller Sicherungen braucht man die Vollsicherung und alle späteren Inkremente in der richtigen Reihenfolge.

Ein synchronisierter Ordner ist keine Datensicherung, weil eine Löschung auf alle Geräte übertragen wird.

Einer Sicherung, die nie testweise wiederhergestellt wurde, darf man nicht vertrauen.
