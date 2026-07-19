(define (domain dijkstra-shortest-path)
  (:requirements :typing :fluents :time :negative-preconditions
                 :universal-preconditions :disjunctive-preconditions)

  ; ── TYPES ─────────────────────────────────────────────────────────────────
  (:types
    node
  )

  ; ── PREDICATES ────────────────────────────────────────────────────────────
  (:predicates
    (adjacent ?a - node ?b - node)
    (visited  ?n - node)          ; nodo con distanza minima definitiva (settled)
  )

  ; ── FUNCTIONS ─────────────────────────────────────────────────────────────
  (:functions
    (distance ?a - node ?b - node)   ; peso arco (già presente nel problema)
    (dist     ?n - node)             ; distanza tentativa/finale da start a ?n
    (global-timer)
  )

  ; ── OROLOGIO GLOBALE ──────────────────────────────────────────────────────
  ; Fa avanzare il tempo in continuo — stesso pattern di tick-timer nel
  ; dominio urban-traffic esistente, già collaudato da ENHSP su questo grafo.
  (:process advance-time
    :parameters ()
    :precondition (and)
    :effect (and (increase (global-timer) #t))
  )

  ; ── SETTLE (evento automatico) ────────────────────────────────────────────
  ; Scatta da solo (nessuna scelta del planner) non appena l'orologio globale
  ; raggiunge la distanza tentativa del nodo. Grazie ai pesi non negativi e al
  ; fatto che relax-edge propaga solo da nodi già settled, quando l'orologio
  ; arriva a (dist ?n) quel valore è già quello minimo definitivo — invariante
  ; di Dijkstra preservato, ma con un controllo O(1) invece di un forall O(N).
  (:event settle-node
    :parameters (?n - node)
    :precondition (and
      (not (visited ?n))
      (<= (dist ?n) (global-timer))
    )
    :effect (and (visited ?n))
  )

  ; ── RELAX (evento automatico) ─────────────────────────────────────────────
  ; Scatta da solo quando un nodo già settled migliora la distanza tentativa
  ; di un vicino non ancora visitato.
  (:event relax-edge
    :parameters (?a - node ?b - node)
    :precondition (and
      (visited ?a)
      (adjacent ?a ?b)
      (not (visited ?b))
      (> (dist ?b) (+ (dist ?a) (distance ?a ?b)))
    )
    :effect (and
      (assign (dist ?b) (+ (dist ?a) (distance ?a ?b)))
    )
  )
)
