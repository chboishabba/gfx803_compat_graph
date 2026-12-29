# Restricted terminal VT-d failure owner

Original drivers/iommu/iommu.c cd1bca7ede9af63b5817ddf0d666ee138438c836. Prerequisites gfx803-terminal-vtd-dma-isolation-candidate.patch f4168a2702fc55e19beeee3067330d7bb6533749; gfx803-vtd-pre-detach-completion-candidate.patch 850a119d7ada35cfac22730effbe6225503e5cd7; gfx803-vtd-checked-detach-consumer-candidate.patch 4eeb28e28d93707d808407603c505afabe89059f. Eight relevant generic-core hunks replayed.

Reserve owner and device/module refs before BME clear. On BME observation, native drain or final postcheck failure, retain exact default domain, cookie and native private storage. Mandatory IOMMU deinit avoids unchecked release attach and native release; generic domain_free refuses before cookie destruction. Core attach, group publication and replacement IOMMU probe refuse retained owner. Positive path releases temporary refs. No new caller.

Deliberate permanent retention on uncertainty; no reaper. Does not retain remapper/root context pages or establish QI lifetime, protect admitted DMA unmap or GPU pages, prevent device-core reprobe fallback, preserve DMA API usability after core deinit, or guarantee PCI BME exclusion. Native private storage is not callable after core deinit. Mandatory AMDGPU removal still unqualified. Excluded and not compiled.
