; Dominio PDDL classico — shortest path (Dijkstra) su un grafo stradale
; Nessuna cinematica continua, nessun :time / :processes: e' un problema
; discreto risolto come piano cost-optimal (costo = somma delle distanze).
;
; Un problema per ogni coppia (POI, nodo target): un piano classico porta
; l'unico agente ("car") da un nodo di partenza a un nodo di arrivo,
; il costo del piano ottimo coincide con la shortest-path distance.
(define (domain dijkstra-shortest-path)
  (:requirements :typing :fluents :action-costs)

  (:types
    node
    car
  )

  (:predicates
    (adjacent ?a - node ?b - node)
    (at       ?c - car  ?n - node)
  )

  (:functions
    (distance    ?a - node ?b - node)
    (total-cost)
  )

  (:action move
    :parameters (?c - car ?a - node ?b - node)
    :precondition (and
      (at ?c ?a)
      (adjacent ?a ?b)
    )
    :effect (and
      (not (at ?c ?a))
      (at ?c ?b)
      (increase (total-cost) (distance ?a ?b))
    )
  )
)
