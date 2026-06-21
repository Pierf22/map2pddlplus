(define (problem current-traffic)
  (:domain urban-traffic)
  (:objects
    st250762995_via_francesco_rizzoli st251152051_via_francesco_rizzoli st280145669_piazza_della_mercanzia_via_cas st386234418_piazza_de_celestini st10979230975_piazza_de_celestini - street
    c1 - car
  )
  (:init
    ; --- adjacency ---
    (adjacent st250762995_via_francesco_rizzoli st251152051_via_francesco_rizzoli)
    (adjacent st251152051_via_francesco_rizzoli st250762995_via_francesco_rizzoli)
    (adjacent st251152051_via_francesco_rizzoli st280145669_piazza_della_mercanzia_via_cas)
    (adjacent st386234418_piazza_de_celestini st10979230975_piazza_de_celestini)
    
    ; --- traffic lights ---
    
    ; --- distances (m) ---
    (= (distance st250762995_via_francesco_rizzoli st251152051_via_francesco_rizzoli) 144.24)
    (= (distance st251152051_via_francesco_rizzoli st250762995_via_francesco_rizzoli) 157.09)
    (= (distance st251152051_via_francesco_rizzoli st280145669_piazza_della_mercanzia_via_cas) 178.12)
    (= (distance st386234418_piazza_de_celestini st10979230975_piazza_de_celestini) 236.34)
    
    ; --- speed limits per arc (m/s) ---
    (= (speed-limit st250762995_via_francesco_rizzoli st251152051_via_francesco_rizzoli) 8.333)
    (= (speed-limit st251152051_via_francesco_rizzoli st250762995_via_francesco_rizzoli) 8.333)
    (= (speed-limit st251152051_via_francesco_rizzoli st280145669_piazza_della_mercanzia_via_cas) 8.333)
    (= (speed-limit st386234418_piazza_de_celestini st10979230975_piazza_de_celestini) 8.333)
    
    ; --- stop signs ---
    
    ; --- car ---
    (at c1 st250762995_via_francesco_rizzoli)
    (= (speed          c1)  0)
    (= (distance-moved c1)  0)
    (= (segment-dist   c1)  0)
    (= (total-distance c1) 0)
    (= (global-timer) 0)
  )
  (:goal (and
    (at c1 st386234418_piazza_de_celestini)
  ))
  (:metric minimize (global-timer))
)