(define (problem city-route)
  (:domain urban-traffic)

  ; Topology: st-start → tl-red → st-mid → ped-cross → tl-green → st-end
  ; tl-red starts red  (~8 s wait), tl-green starts green (no stop).
  ; Pedestrians cross ped-cross from t=18 for 10 s.
  (:objects
    tl-red tl-green    - traffic-light
    st-start st-mid st-end - street
    ped-cross          - crossing
    car1               - car
  )

  (:init
    ; Road graph
    (adjacent st-start tl-red)
    (adjacent tl-red   st-mid)
    (adjacent st-mid   ped-cross)
    (adjacent ped-cross tl-green)
    (adjacent tl-green st-end)

    ; Arc distances (m)
    (= (distance st-start tl-red)    80)
    (= (distance tl-red   st-mid)    30)
    (= (distance st-mid   ped-cross) 55)
    (= (distance ped-cross tl-green) 30)
    (= (distance tl-green st-end)    40)

    ; Speed limits per arc (m/s)
    (= (speed-limit st-start tl-red)    13.89)   ; 50 km/h
    (= (speed-limit tl-red   st-mid)     8.33)   ; 30 km/h
    (= (speed-limit st-mid   ped-cross)  8.33)
    (= (speed-limit ped-cross tl-green)  8.33)
    (= (speed-limit tl-green st-end)    13.89)   ; 50 km/h

    ; tl-red: starts red, switches to green after 8 s
    (light-red tl-red)
    (= (signal-timer tl-red)  0)
    (= (red-dur      tl-red)  8)
    (= (green-dur    tl-red) 25)
    (= (yellow-dur   tl-red)  4)

    ; tl-green: starts green, car passes without stopping
    (light-green tl-green)
    (= (signal-timer tl-green)  0)
    (= (red-dur      tl-green) 10)
    (= (green-dur    tl-green) 30)
    (= (yellow-dur   tl-green)  4)

    ; Pedestrian crossing: active from t=18 for 10 s
    (= (ped-timer ped-cross)  0)
    (= (ped-start ped-cross) 18)
    (= (ped-dur   ped-cross) 10)

    ; Car initial state
    (at car1 st-start)
    (= (speed          car1)  0)
    (= (speed-cap      car1)  0)
    (= (accel          car1)  2)
    (= (decel          car1)  4)
    (= (brake-dist     car1) 25)
    (= (distance-moved car1)  0)
    (= (segment-dist   car1)  0)
    (= (brake-from     car1)  0)
  )

  (:goal (at car1 st-end))
)
