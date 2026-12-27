// SPDX-License-Identifier: AGPL-3.0-or-later
// Commercial license available
// © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
// © Code 2020–2026 Miroslav Šotek. All rights reserved.
// ORCID: 0009-0009-3560-0851
// Contact: www.anulum.li | protoscience@anulum.li
// Loop Timing Witness — public neural carrier, crate-internal controls

//! Hold the whole-token check behind the closed schema to every kind of token.
//!
//! No document reaches its refusal through the public reader, because the schema's
//! patterns end with the text. So the typed carrier is damaged here, and the schema
//! has to refuse the same document.

use super::{NOT_CLOSED, SCHEMA, whole_tokens};
use serde_json::Value;

/// The shared neural corpus of `tests/test_neural_manifest_refusal_corpus.py`.
const CORPUS: &str = include_str!("../data/neural-manifest-refusals.json");

#[test]
fn a_final_newline_behind_any_token_is_refused_by_the_schema_and_behind_it() {
    let corpus: Value = serde_json::from_str(CORPUS).expect("corpus");
    let outcome = |document: &Value| {
        whole_tokens(&serde_json::from_value(document.clone()).expect("typed carrier"))
    };
    assert_eq!(outcome(&corpus["base"]), Ok(()));
    for token in [
        "/run_id",
        "/sc_body_pins/hdl~1sc_lif_neuron.v",
        "/sc_body_pins/tests~1test_cosim_gen_and_check.py",
        "/source_files/0/sha256",
        "/tool_receipt/sha256",
        "/source_contract_ref/sha256",
        "/channels/0/capture/sha256",
        "/channels/2/markers/sha256",
    ] {
        let mut document = corpus["base"].clone();
        let text = document.pointer_mut(token).expect("token");
        *text = format!("{}\n", text.as_str().expect("text")).into();
        assert_eq!(outcome(&document), Err(NOT_CLOSED.to_owned()), "{token}");
        let location = token[1..].replace("~1", "/");
        assert_eq!(SCHEMA.locations(&document), [location]);
    }
}
