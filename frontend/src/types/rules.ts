import type {
  ComparisonOperator,
  LogicalOperator,
  RuleCoverageLevel,
} from "./enums";

export type PrimitiveScalar = string | number | boolean;
export type RuleValue = PrimitiveScalar | string[] | number[];

export interface ComparisonRuleNode {
  node_type: "comparison";
  rule_id: string;
  field_key: string;
  op: ComparisonOperator;
  value: RuleValue;
  max_value?: number | string | null;
  units?: string | null;
  source_version_id: string;
  reason_code: string;
}

export interface LogicalRuleNode {
  node_type: "logical";
  op: LogicalOperator;
  children: RuleExpression[];
}

export type RuleExpression = LogicalRuleNode | ComparisonRuleNode;

export interface EligibilityRuleDoc {
  id: string;
  scheme_version_id: string;
  expression: RuleExpression;
  coverage_level: RuleCoverageLevel;
  source_version_id: string;
  reason_code: string;
  is_synthetic: boolean;
}
