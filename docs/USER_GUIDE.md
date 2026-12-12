# User guide

## Configure a scenario

Open **Configuration** and pick a preset or saved scenario. Adjust capacity, demand, shifts, costs, distributions, and inventory in the expandable groups. Enter an elapsed minute and active count for a shift. Demand period endpoints must increase. Use the name field with **Save new** or **Update named**. Duplicate operates on the selected scenario and uses an available name. **Refresh JSON from fields** synchronizes the advanced editor before copying it. Use **Apply JSON** to validate a pasted configuration.

## Run and inspect

**Run simulation** calculates the backend results and refreshes the analyses. **Live simulation** starts at the opening time. **Start** plays the timeline, **Pause** freezes it, **Resume** continues, **Step** applies a single recorded event, **Stop** stops the current playback, and **Reset** clears it. Playback speed controls simulated minutes per real second using the selected multiplier. The full event history can be filtered by category, order/customer ID, resource pool and number, or elapsed minute range. Export the unfiltered chronological history from the same page.

Operations views show measurements for the last finished backend run. Time-window controls narrow relevant charts. Inventory highlights ingredients at or below safety stock during playback. Waiting and financial values with no meaningful denominator use the handling described in the formula reference.

## Read the simulation tables

**Queuing analysis** lists each arriving customer. The assigned cashier's columns record service start and end in elapsed minutes. The clock column shows the actual in-simulation arrival time. The random digits summarize the first uniform variate of each relevant distribution draw.

**Inventory simulation** lists requirements, shortages, purchases, receipts, and returns for the selected ingredient. Beginning and ending stock are measured at the event boundary. A supplier receipt starts the next cycle. The purchase row records lead time and the last column shows the minutes to the next outstanding receipt. Use the notebook for standalone replications and optimization exercises.

## Export

**Reports & documentation** exports metrics CSV, events CSV, a financial Excel workbook, and a PDF. The PDF includes the latest run . Install the Python dependencies in `requirements.txt` if the PDF or workbook is unavailable. For a reproducible starter experiment, use the included notebook or evidence generator.
