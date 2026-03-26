import pytest
import pandas as pd
import numpy as np
from src.collect.validator import (
    ValidationLevel, ValidationStatus, ValidationResult,
    ValidationRule, NotNullRule, RangeRule, UniqueRule, DataTypeRule, CustomRule,
    DataValidator, DailyBarValidator, FinancialIndicatorValidator
)


class TestValidationResult:
    def test_init(self):
        """测试验证结果初始化"""
        result = ValidationResult(
            status=ValidationStatus.PASS,
            message="Test message",
            level=ValidationLevel.ERROR,
            details={"key": "value"},
            row_indices=[1, 2, 3]
        )
        assert result.status == ValidationStatus.PASS
        assert result.message == "Test message"
        assert result.level == ValidationLevel.ERROR
        assert result.details == {"key": "value"}
        assert result.row_indices == [1, 2, 3]
    
    def test_is_passed(self):
        """测试是否通过验证"""
        pass_result = ValidationResult(
            status=ValidationStatus.PASS,
            message="Passed"
        )
        assert pass_result.is_passed()
        
        fail_result = ValidationResult(
            status=ValidationStatus.FAIL,
            message="Failed"
        )
        assert not fail_result.is_passed()
    
    def test_is_warning(self):
        """测试是否是警告"""
        warning_result = ValidationResult(
            status=ValidationStatus.WARNING,
            message="Warning"
        )
        assert warning_result.is_warning()
        
        pass_result = ValidationResult(
            status=ValidationStatus.PASS,
            message="Passed"
        )
        assert not pass_result.is_warning()
    
    def test_is_failed(self):
        """测试是否失败"""
        fail_result = ValidationResult(
            status=ValidationStatus.FAIL,
            message="Failed"
        )
        assert fail_result.is_failed()
        
        pass_result = ValidationResult(
            status=ValidationStatus.PASS,
            message="Passed"
        )
        assert not pass_result.is_failed()
    
    def test_to_dict(self):
        """测试转换为字典"""
        result = ValidationResult(
            status=ValidationStatus.FAIL,
            message="Test message",
            level=ValidationLevel.ERROR,
            details={"key": "value"},
            row_indices=[1, 2, 3]
        )
        result_dict = result.to_dict()
        assert result_dict["status"] == "fail"
        assert result_dict["message"] == "Test message"
        assert result_dict["level"] == "error"
        assert result_dict["details"] == {"key": "value"}
        assert result_dict["row_count"] == 3


class TestValidationRule:
    def test_init(self):
        """测试验证规则初始化"""
        rule = ValidationRule(
            name="test_rule",
            description="Test rule",
            level=ValidationLevel.WARNING
        )
        assert rule.name == "test_rule"
        assert rule.description == "Test rule"
        assert rule.level == ValidationLevel.WARNING
    
    def test_str(self):
        """测试规则字符串表示"""
        rule = ValidationRule(
            name="test_rule",
            description="Test rule"
        )
        assert str(rule) == "test_rule: Test rule"
    
    def test_validate_not_implemented(self):
        """测试验证方法未实现"""
        rule = ValidationRule(name="test_rule")
        with pytest.raises(NotImplementedError):
            rule.validate(pd.DataFrame())


class TestNotNullRule:
    def test_validate_pass(self):
        """测试非空规则验证通过"""
        df = pd.DataFrame({
            "col1": [1, 2, 3],
            "col2": ["a", "b", "c"]
        })
        rule = NotNullRule(columns=["col1", "col2"])
        result = rule.validate(df)
        assert result.is_passed()
    
    def test_validate_fail(self):
        """测试非空规则验证失败"""
        df = pd.DataFrame({
            "col1": [1, None, 3],
            "col2": ["a", "b", None]
        })
        rule = NotNullRule(columns=["col1", "col2"])
        result = rule.validate(df)
        assert result.is_failed()
    
    def test_validate_column_not_found(self):
        """测试非空规则列不存在"""
        df = pd.DataFrame({
            "col1": [1, 2, 3]
        })
        rule = NotNullRule(columns=["col1", "col2"])
        result = rule.validate(df)
        assert result.is_failed()


class TestRangeRule:
    def test_validate_pass(self):
        """测试范围规则验证通过"""
        df = pd.DataFrame({
            "col1": [1, 2, 3],
            "col2": [1.5, 2.5, 3.5]
        })
        rule = RangeRule(column="col1", min_val=1, max_val=3)
        result = rule.validate(df)
        assert result.is_passed()
    
    def test_validate_fail_min(self):
        """测试范围规则最小值验证失败"""
        df = pd.DataFrame({
            "col1": [0, 2, 3]
        })
        rule = RangeRule(column="col1", min_val=1)
        result = rule.validate(df)
        assert result.is_failed()
    
    def test_validate_fail_max(self):
        """测试范围规则最大值验证失败"""
        df = pd.DataFrame({
            "col1": [1, 2, 4]
        })
        rule = RangeRule(column="col1", max_val=3)
        result = rule.validate(df)
        assert result.is_failed()
    
    def test_validate_column_not_found(self):
        """测试范围规则列不存在"""
        df = pd.DataFrame({
            "col1": [1, 2, 3]
        })
        rule = RangeRule(column="col2", min_val=1)
        result = rule.validate(df)
        assert result.is_failed()


class TestUniqueRule:
    def test_validate_pass(self):
        """测试唯一性规则验证通过"""
        df = pd.DataFrame({
            "col1": [1, 2, 3],
            "col2": ["a", "b", "c"]
        })
        rule = UniqueRule(columns=["col1", "col2"])
        result = rule.validate(df)
        assert result.is_passed()
    
    def test_validate_fail(self):
        """测试唯一性规则验证失败"""
        df = pd.DataFrame({
            "col1": [1, 2, 1],
            "col2": ["a", "b", "a"]
        })
        rule = UniqueRule(columns=["col1", "col2"])
        result = rule.validate(df)
        assert result.is_failed()
    
    def test_validate_column_not_found(self):
        """测试唯一性规则列不存在"""
        df = pd.DataFrame({
            "col1": [1, 2, 3]
        })
        rule = UniqueRule(columns=["col1", "col2"])
        result = rule.validate(df)
        assert result.is_failed()


class TestDataTypeRule:
    def test_validate_pass_int(self):
        """测试数据类型规则整数验证通过"""
        df = pd.DataFrame({
            "col1": [1, 2, 3]
        })
        rule = DataTypeRule(column="col1", expected_type=int)
        result = rule.validate(df)
        assert result.is_passed()
    
    def test_validate_pass_float(self):
        """测试数据类型规则浮点数验证通过"""
        df = pd.DataFrame({
            "col1": [1.1, 2.2, 3.3]
        })
        rule = DataTypeRule(column="col1", expected_type=float)
        result = rule.validate(df)
        assert result.is_passed()
    
    def test_validate_pass_str(self):
        """测试数据类型规则字符串验证通过"""
        df = pd.DataFrame({
            "col1": ["a", "b", "c"]
        })
        rule = DataTypeRule(column="col1", expected_type=str)
        result = rule.validate(df)
        assert result.is_passed()
    
    def test_validate_fail(self):
        """测试数据类型规则验证失败"""
        df = pd.DataFrame({
            "col1": [1, "2", 3]
        })
        rule = DataTypeRule(column="col1", expected_type=int)
        result = rule.validate(df)
        assert result.is_failed()
    
    def test_validate_column_not_found(self):
        """测试数据类型规则列不存在"""
        df = pd.DataFrame({
            "col1": [1, 2, 3]
        })
        rule = DataTypeRule(column="col2", expected_type=int)
        result = rule.validate(df)
        assert result.is_failed()


class TestCustomRule:
    def test_validate_pass(self):
        """测试自定义规则验证通过"""
        df = pd.DataFrame({
            "col1": [1, 2, 3]
        })
        rule = CustomRule(
            name="test_rule",
            validate_func=lambda df: (df["col1"] > 0).all(),
            message="Values must be greater than 0"
        )
        result = rule.validate(df)
        assert result.is_passed()
    
    def test_validate_fail(self):
        """测试自定义规则验证失败"""
        df = pd.DataFrame({
            "col1": [1, -2, 3]
        })
        rule = CustomRule(
            name="test_rule",
            validate_func=lambda df: (df["col1"] > 0).all(),
            message="Values must be greater than 0"
        )
        result = rule.validate(df)
        assert result.is_failed()
    
    def test_validate_error(self):
        """测试自定义规则验证错误"""
        df = pd.DataFrame({
            "col1": [1, 2, 3]
        })
        rule = CustomRule(
            name="test_rule",
            validate_func=lambda df: df["col2"].sum(),
            message="Test error"
        )
        result = rule.validate(df)
        assert result.is_failed()


class TestDataValidator:
    def test_init(self):
        """测试数据验证器初始化"""
        validator = DataValidator(stop_on_first_error=True)
        assert validator.stop_on_first_error
    
    def test_add_rule(self):
        """测试添加验证规则"""
        validator = DataValidator()
        rule = NotNullRule(columns=["col1"])
        validator.add_rule(rule)
        assert len(validator._rules) == 1
    
    def test_remove_rule(self):
        """测试移除验证规则"""
        validator = DataValidator()
        rule1 = NotNullRule(columns=["col1"])
        rule2 = RangeRule(column="col1", min_val=1)
        validator.add_rule(rule1)
        validator.add_rule(rule2)
        assert len(validator._rules) == 2
        
        validator.remove_rule("not_null")
        assert len(validator._rules) == 1
        assert validator._rules[0].name == "range"
    
    def test_clear_rules(self):
        """测试清空验证规则"""
        validator = DataValidator()
        rule1 = NotNullRule(columns=["col1"])
        rule2 = RangeRule(column="col1", min_val=1)
        validator.add_rule(rule1)
        validator.add_rule(rule2)
        assert len(validator._rules) == 2
        
        validator.clear_rules()
        assert len(validator._rules) == 0
    
    def test_validate_empty_dataframe(self):
        """测试验证空DataFrame"""
        validator = DataValidator()
        result = validator.validate(pd.DataFrame())
        assert result.is_warning()
    
    def test_validate_pass(self):
        """测试验证通过"""
        df = pd.DataFrame({
            "col1": [1, 2, 3],
            "col2": ["a", "b", "c"]
        })
        validator = DataValidator()
        validator.add_rule(NotNullRule(columns=["col1", "col2"]))
        result = validator.validate(df)
        assert result.is_passed()
    
    def test_validate_fail(self):
        """测试验证失败"""
        df = pd.DataFrame({
            "col1": [1, None, 3],
            "col2": ["a", "b", "c"]
        })
        validator = DataValidator()
        validator.add_rule(NotNullRule(columns=["col1", "col2"]))
        result = validator.validate(df)
        assert result.is_failed()
    
    def test_validate_batch(self):
        """测试批量验证"""
        df1 = pd.DataFrame({
            "col1": [1, 2, 3],
            "col2": ["a", "b", "c"]
        })
        df2 = pd.DataFrame({
            "col1": [1, None, 3],
            "col2": ["a", "b", "c"]
        })
        
        validator = DataValidator()
        validator.add_rule(NotNullRule(columns=["col1", "col2"]))
        results = validator.validate_batch([df1, df2], names=["df1", "df2"])
        
        assert len(results) == 2
        assert results[0].is_passed()
        assert results[1].is_failed()


class TestDailyBarValidator:
    def test_init(self):
        """测试日线行情数据验证器初始化"""
        validator = DailyBarValidator()
        assert len(validator._rules) > 0


class TestFinancialIndicatorValidator:
    def test_init(self):
        """测试财务指标数据验证器初始化"""
        validator = FinancialIndicatorValidator()
        assert len(validator._rules) > 0
