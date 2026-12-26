#ifndef WILDFIRE_MGR_H
#define WILDFIRE_MGR_H

#include "cubesat_types.h"
#include "comms_mgr.h"

/* Integer fixed-point contextual TIR pixel (Kelvin, 0..1000). */
typedef struct {
    uint16_t t_mwir_k;      /* 3.9 um mid-wave IR brightness temperature */
    uint16_t t_lwir_k;      /* 11 um long-wave IR brightness temperature */
    uint16_t vis_refl_pm;   /* Visible reflectance (per-mille, 0..1000) */
    uint16_t bg_mwir_k;     /* Contextual background MWIR temperature */
    int16_t  lat_cdeg;      /* Latitude (centi-degrees) */
    int16_t  lon_cdeg;      /* Longitude (centi-degrees) */
    uint8_t  sun_glint_ang; /* Specular sun-glint angle from nadir (deg) */
} tir_pixel_t;

typedef struct {
    uint32_t frames_analyzed;
    uint32_t hotspots_detected;
    uint32_t glint_rejected;
    bool     pay_powered;
} wildfire_mgr_t;

void wildfire_init(wildfire_mgr_t *w);
void wildfire_set_power(wildfire_mgr_t *w, bool enable);

/* Returns true if pixel is a confirmed wildfire hotspot (rejects water sun-glint). */
bool wildfire_process_pixel(wildfire_mgr_t *w, const tir_pixel_t *px,
                            uint32_t met_sec, comms_mgr_t *comms);

#endif /* WILDFIRE_MGR_H */
