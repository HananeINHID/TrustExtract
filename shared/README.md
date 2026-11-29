# Shared contracts

The [approved V1 interface contract](interface_contract_v1.md) defines the exact cloud extraction request, response, and placeholder behavior. Use the [synthetic examples](examples/) to see the wire format.

- [Document schema](schemas/document.schema.json) describes local document metadata.
- [Pseudonymized request schema](schemas/pseudonymized_document.schema.json) describes the approved cloud payload.
- [Extraction result schema](schemas/extraction_result.schema.json) describes the remote response.
- [Entity types](constants/entity_types.json) lists placeholder categories.

The browser-to-companion API is a separate loopback interface. The reconstruction mapping stays within the device boundary and is excluded from cloud requests.
