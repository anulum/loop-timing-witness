// SPDX-License-Identifier: AGPL-3.0-or-later
// Commercial license available
// © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
// © Code 2020–2026 Miroslav Šotek. All rights reserved.
// ORCID: 0009-0009-3560-0851
// Contact: www.anulum.li | protoscience@anulum.li
// Loop Timing Witness — report tables, crate-internal controls

//! Hold the table writer to Python's `csv.DictWriter` for the shared corpus.
//!
//! The schemas admit no run or campaign identifier with a comma, a quote or a
//! line break, so the identifiers of a report never need the quoting rules.
//! `tests/test_control_series_corpus.py` writes tables with such cells through
//! Python's report writer and requires the committed file to equal them; this
//! test requires the same bytes here.

use super::csv_table;
use crate::control_json::decode_object;

/// The shared corpus of CSV texts, records and written tables.
const CORPUS: &str = include_str!("../data/control-csv-cases.json");

#[test]
fn every_corpus_table_is_written_as_python_writes_it() {
    let (corpus, _) = decode_object(CORPUS.as_bytes(), "corpus").expect("corpus");
    let tables = corpus["tables"].as_array().expect("tables");
    assert!(!tables.is_empty());
    for table in tables {
        let columns: Vec<&str> = table["columns"]
            .as_array()
            .expect("columns")
            .iter()
            .map(|name| name.as_str().expect("column name"))
            .collect();
        let rows: Vec<_> = table["rows"]
            .as_array()
            .expect("rows")
            .iter()
            .map(|row| row.as_object().expect("row").clone())
            .collect();
        let text = String::from_utf8(csv_table(&columns, &rows)).expect("UTF-8 table");
        assert_eq!(text, table["text"].as_str().expect("text"));
    }
}
