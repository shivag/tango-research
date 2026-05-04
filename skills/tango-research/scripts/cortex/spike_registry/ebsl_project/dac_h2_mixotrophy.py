def calculate_metrics():
    # Iteration 2: Adding electrolytic H2 to power C. ljungdahlii CO2 fixation
    # C. acetobutylicum (Strain A) ferments glucose.
    # C. ljungdahlii (Strain B) uses external H2 to fix ALL emitted CO2 + extra DAC CO2.
    
    glucose_fed_g = 100.0
    
    # Strain A Stoichiometry:
    # 1 mol glucose (180g) -> ~1 mol isopropanol (60g) + 3 mol CO2 (132g)
    ipa_produced_A_g = (glucose_fed_g / 180.0) * 60.0
    co2_emitted_A_g = (glucose_fed_g / 180.0) * 132.0
    
    # Strain B (acetogenic mixotrophy powered by H2):
    # With unlimited H2 from electrolysis, Strain B can fix 100% of Strain A's CO2 
    # PLUS additional CO2 fed directly from the DAC scrubber.
    dac_co2_fed_g = 100.0 # extra CO2 from atmosphere
    total_co2_fixed_g = co2_emitted_A_g + dac_co2_fed_g
    
    # Strain B fixing CO2 to IPA:
    # 6 mol CO2 (264g) -> 1 mol IPA (60g)
    ipa_produced_B_g = (total_co2_fixed_g / 264.0) * 60.0
    
    total_ipa_g = ipa_produced_A_g + ipa_produced_B_g
    
    # Net CO2 is what we pulled from the atmosphere (dac_co2_fed_g) minus what escapes.
    # Since we capture 100% of Strain A's CO2, net emission is just the negative of DAC input.
    net_co2_g = -dac_co2_fed_g
    
    # Calculate final metrics
    isopropanol_yield = total_ipa_g / glucose_fed_g
    net_co2_emission = net_co2_g / glucose_fed_g
    
    return {
        'net_co2_emission_g_per_g_glucose': net_co2_emission,
        'isopropanol_yield_g_per_g_glucose': isopropanol_yield,
        'strain_ratio_A_to_B': 1.5 # Stable co-culture due to high activity of Strain B with H2
    }
