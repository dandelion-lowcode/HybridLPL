/-
  HybridPLCore.MainTheorems: entry point importing the whole development and printing the axioms
  (`#print axioms`) of its principal theorems. Paper results:
  - Theorem 1 (Composition Equivalence and Order Independence): section 1
    (`specialize_checked_eq_direct`, `compose_order_independent`, `failure_perm`).
  - Theorem 2 (Family-Based Correspondence): section 3
    (`eval_analyzeFamilySym_eq_analyzeProduct`, `symbolic_conflict_iff_failure`).
  - Lemma 1 (Exact Addressability): section 5
    (`exact_site_addressability`, `bounded_site_counterexample`, `exact_addrReq_addressability`).
  - Theorem 3 (Semantic Soundness and Restricted Exactness): section 6
    (`checked_positive`, `checked_export_never_excludes`, `checked_exact`,
    `checked_weakest_restriction`).
-/
import HybridPLCore.Formula
import HybridPLCore.LanguageSyntax
import HybridPLCore.DomainSemantics
import HybridPLCore.RealizableModels
import HybridPLCore.NestedModels
import HybridPLCore.Modules
import HybridPLCore.Composition
import HybridPLCore.Lifted
import HybridPLCore.Specialization
import HybridPLCore.GuardedCollections
import HybridPLCore.Reachability
import HybridPLCore.Capabilities
import HybridPLCore.SymbolicCapabilities
import HybridPLCore.Interfaces
import HybridPLCore.ContextualEquivalence
import HybridPLCore.Coverage
import HybridPLCore.Initialization
import HybridPLCore.Addressability
import HybridPLCore.CounterexampleBounds
import HybridPLCore.Outcomes
import HybridPLCore.SymbolicAnalysis
import HybridPLCore.WellFormed
import HybridPLCore.CheckedComposition
import HybridPLCore.OrderIndependence
import HybridPLCore.Soundness
import HybridPLCore.SymbolicConflicts
import HybridPLCore.FeatureConstraints
import HybridPLCore.OpenInterface
import HybridPLCore.Counterexamples

namespace HybridPLCore

-- 1. Composition, lifting, specialization (Theorem 1: Composition Equivalence and Order Independence)
#print axioms specialize_lift_eq_deriveDirect
#print axioms specialize_checked_eq_direct
#print axioms compose_success_iff
#print axioms validComposition_unique
#print axioms compose_order_independent
#print axioms failure_perm

-- 2. Grammar reachability
#print axioms eval_symReachable_iff_prodReachableBound
#print axioms mem_prodReachableBound_iff_prodReachable
#print axioms mem_prodReachable_iff
#print axioms reachable_iff_mem

-- 3. Symbolic/product capability & analysis correspondence (Theorem 2: Family-Based Correspondence)
#print axioms extractCap_compositional
#print axioms eval_symAny
#print axioms eval_symAll
#print axioms eval_symFindOrDefault
#print axioms eval_symDistinctIds
#print axioms filterGuarded_symReachableProds
#print axioms filterGuarded_symReachableConstructors
#print axioms filterGuarded_symActiveSitesForRef
#print axioms eval_symRealizable
#print axioms eval_symWithLength
#print axioms eval_analyzeFamilySym_eq_analyzeProduct
#print axioms symWellFormed_spec
#print axioms symExactFragment_spec
#print axioms conflict_free_iff
#print axioms symbolic_conflict_iff_failure

-- 4. Realizable schema fragment (forests, nested containment), tree models, presence patterns,
--    and the absence of single-instance classes
#print axioms checkRealizable_iff
#print axioms mandWalk_of_reqAddr
#print axioms treeModel_admissible
#print axioms canonPos_ok
#print axioms canonical_posSet
#print axioms twoTop_posSet
#print axioms realizable_has_admissible_model
#print axioms treeModel_ref_context
#print axioms hardWitness_model_admissible
#print axioms admissible_induces_presencePattern
#print axioms presencePattern_realizable
#print axioms unforced_attr_omission_model
#print axioms twoTargets_posSet
#print axioms every_class_two_instances
#print axioms no_single_instance_class
#print axioms nonUnique_collision_model

-- 5. Exact semantic site addressability & small-model counterexample bounds (Lemma 1: Exact Addressability)
#print axioms decodeSpelling_coherent
#print axioms hardWitnessVal_defeats_noncovering
#print axioms siteAddressed_iff_union_of_unique_binding
#print axioms siteAddressed_iff_union
#print axioms siteAddressed_eachStoredTarget
#print axioms multiValued_two_targets_admissible
#print axioms singleValued_two_targets_rejected
#print axioms opaque_not_decodable
#print axioms unsupported_naming_domains
#print axioms opaque_key_not_realizable
#print axioms aggregate_init_insufficient
#print axioms derivedGoodAddr_sound
#print axioms siteWide_implies_targetWise
#print axioms lexical_mismatch_counterexample
#print axioms unforced_naming_counterexample
#print axioms nonUnique_naming_counterexample
#print axioms undeclared_naming_counterexample
#print axioms not_bindingDesignOk_counterexample
#print axioms exact_site_addressability
#print axioms exact_site_addressability_union
#print axioms alternative_sites_bounded_counterexamples
#print axioms bounded_site_counterexample
#print axioms exact_addrReq_addressability
#print axioms twGuaranteed_sound
#print axioms targetWise_counterexample
#print axioms exact_targetWise_addressability
#print axioms productTwGuaranteed_sound
#print axioms productTwGuaranteed_complete
#print axioms productTwIncompat_counterexample
#print axioms eval_symTwGuaranteed
#print axioms eval_symTwIncompat

-- 6. Semantic soundness & addressability-inclusive family feature constraints
--    (Theorem 3: Semantic Soundness and Restricted Exactness)
#print axioms compatible_sound
#print axioms incompatible_sound
#print axioms phiC_semantic
#print axioms phiI_semantic
#print axioms semantic_export
#print axioms exact_no_undetermined
#print axioms exact_semantic
#print axioms exact_exportedConstraint
#print axioms weakest_semantic_constraint
#print axioms checked_positive
#print axioms checked_export_never_excludes
#print axioms checked_exact
#print axioms checked_weakest_restriction
#print axioms checkedPhiC_failure_witness

-- 7. Contextual substitutability for the actual analyzer
#print axioms contextual_substitutability_analysis
#print axioms contextual_semantic_guarantees

-- 8. Counterexamples, quantifier boundaries, and adversarial cases
#print axioms star_has_bounded_collision
#print axioms forgotten_call_changes_analysis
#print axioms abstract_lexical_counterexample
#print axioms absent_context_with_concrete_target
#print axioms targetWise_does_not_imply_siteWide
#print axioms targetWise_partition_exact
#print axioms targetWise_key_vs_collision_exact
#print axioms alternative_bindings_rejected
#print axioms arbitrary_unrelated_classes_exact
#print axioms multiple_containment_roles_exact
#print axioms single_valued_roles_same_target_incompat
#print axioms single_valued_target_without_key_incompat
#print axioms repeatable_target_key_vs_nonkey_exact
#print axioms lexical_mismatch_and_feature_repairs
#print axioms mandatory_cross_refs_populated_in_counterexample
#print axioms disjunctive_invariant_optional_naming_exact
#print axioms two_unique_bindings_union_ambiguous
#print axioms nested_containment_exact
#print axioms single_valued_chain_incompat
#print axioms optional_recursion_exact
#print axioms mandatory_cycle_outside_fragment

-- 9. Analyzer-relative weakest sufficient conditions (outcome level)
#print axioms exportedConstraint_never_excludes_compatible
#print axioms weakest_sufficient_constraint
#print axioms phiC_weakest_sufficient

-- 10. Reference-based edges: well-formedness only, no capability facts
#print axioms extractGraphCap_refEdges
#print axioms extractCap_withRefEdges
#print axioms analyzeProduct_withRefEdges
#print axioms symRefEdgeTyped_spec
#print axioms StructuralEquiv.wf
#print axioms compose_interfaces
#print axioms refEdge_regression
#print axioms refEdge_family_regression

-- 11. Identity conflicts are per configuration
#print axioms exclusive_duplicate_ids_wellFormed

-- 12. Attribute refinements narrow the tool inputs that set the attribute
#print axioms toolInit_refinement_wellFormed
#print axioms toolInit_unrefined_mismatch_malformed

end HybridPLCore
