"""
数据验证器

提供多种数据验证规则，确保采集数据质量
"""
import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Optional, Callable, Union
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class ValidationLevel(str, Enum):
    """验证级别"""
    WARNING = 'warning'  # 警告，但不阻止
    ERROR = 'error'      # 错误，阻止后续操作
    CRITICAL = 'critical'  # 严重错误


class ValidationStatus(str, Enum):
    """验证结果状态"""
    PASS = 'pass'
    WARNING = 'warning'
    FAIL = 'fail'


@dataclass
class ValidationResult:
    """
    验证结果
    
    Attributes:
        status: 验证状态
        message: 验证消息
        level: 验证级别
        details: 详细信息
        row_indices: 问题行索引（可选）
    """
    status: ValidationStatus
    message: str
    level: ValidationLevel = ValidationLevel.ERROR
    details: Dict[str, Any] = field(default_factory=dict)
    row_indices: Optional[List[int]] = None
    
    def is_passed(self) -> bool:
        """是否通过验证"""
        return self.status == ValidationStatus.PASS
    
    def is_warning(self) -> bool:
        """是否是警告"""
        return self.status == ValidationStatus.WARNING
    
    def is_failed(self) -> bool:
        """是否失败"""
        return self.status == ValidationStatus.FAIL
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "status": self.status.value,
            "message": self.message,
            "level": self.level.value,
            "details": self.details,
            "row_count": len(self.row_indices) if self.row_indices else 0
        }


class ValidationRule:
    """
    验证规则基类
    """
    
    def __init__(
        self,
        name: str,
        description: str = "",
        level: ValidationLevel = ValidationLevel.ERROR
    ):
        """
        Args:
            name: 规则名称
            description: 规则描述
            level: 验证级别
        """
        self.name = name
        self.description = description
        self.level = level
    
    def validate(self, df: pd.DataFrame) -> ValidationResult:
        """
        验证 DataFrame
        
        Args:
            df: DataFrame
            
        Returns:
            验证结果
        """
        raise NotImplementedError
    
    def __str__(self) -> str:
        return f"{self.name}: {self.description}"


class NotNullRule(ValidationRule):
    """非空验证规则"""
    
    def __init__(
        self, 
        columns: List[str],
        level: ValidationLevel = ValidationLevel.ERROR
    ):
        super().__init__(
            name="not_null",
            description=f"Columns {columns} cannot be null",
            level=level
        )
        self.columns = columns
    
    def validate(self, df: pd.DataFrame) -> ValidationResult:
        results = []
        all_indices = []
        
        for col in self.columns:
            if col not in df.columns:
                return ValidationResult(
                    status=ValidationStatus.FAIL,
                    message=f"Column '{col}' not found",
                    level=self.level
                )
            
            null_mask = df[col].isnull()
            null_count = null_mask.sum()
            
            if null_count > 0:
                results.append(f"{col}: {null_count} null values")
                all_indices.extend(df[null_mask].index.tolist())
        
        if results:
            return ValidationResult(
                status=ValidationStatus.FAIL,
                message="Null values found: " + "; ".join(results),
                level=self.level,
                details={"columns": self.columns},
                row_indices=list(set(all_indices))
            )
        
        return ValidationResult(
            status=ValidationStatus.PASS,
            message="All columns have no null values"
        )


class RangeRule(ValidationRule):
    """范围验证规则"""
    
    def __init__(
        self,
        column: str,
        min_val: Optional[Union[int, float]] = None,
        max_val: Optional[Union[int, float]] = None,
        inclusive: bool = True,
        level: ValidationLevel = ValidationLevel.ERROR
    ):
        """
        Args:
            column: 列名
            min_val: 最小值
            max_val: 最大值
            inclusive: 是否包含边界
            level: 验证级别
        """
        super().__init__(
            name="range",
            description=f"Column '{column}' must be in range [{min_val}, {max_val}]",
            level=level
        )
        self.column = column
        self.min_val = min_val
        self.max_val = max_val
        self.inclusive = inclusive
    
    def validate(self, df: pd.DataFrame) -> ValidationResult:
        if self.column not in df.columns:
            return ValidationResult(
                status=ValidationStatus.FAIL,
                message=f"Column '{self.column}' not found",
                level=self.level
            )
        
        series = pd.to_numeric(df[self.column], errors='coerce')
        violations = []
        
        if self.min_val is not None:
            if self.inclusive:
                mask = series < self.min_val
            else:
                mask = series <= self.min_val
            
            count = mask.sum()
            if count > 0:
                violations.append(f"{count} values below {self.min_val}")
        
        if self.max_val is not None:
            if self.inclusive:
                mask = series > self.max_val
            else:
                mask = series >= self.max_val
            
            count = mask.sum()
            if count > 0:
                violations.append(f"{count} values above {self.max_val}")
        
        if violations:
            return ValidationResult(
                status=ValidationStatus.FAIL,
                message=f"Range violation in '{self.column}': " + "; ".join(violations),
                level=self.level,
                details={"column": self.column}
            )
        
        return ValidationResult(
            status=ValidationStatus.PASS,
            message=f"All values in '{self.column}' are within range"
        )


class UniqueRule(ValidationRule):
    """唯一性验证规则"""
    
    def __init__(
        self,
        columns: List[str],
        level: ValidationLevel = ValidationLevel.ERROR
    ):
        super().__init__(
            name="unique",
            description=f"Columns {columns} must be unique",
            level=level
        )
        self.columns = columns
    
    def validate(self, df: pd.DataFrame) -> ValidationResult:
        for col in self.columns:
            if col not in df.columns:
                return ValidationResult(
                    status=ValidationStatus.FAIL,
                    message=f"Column '{col}' not found",
                    level=self.level
                )
        
        duplicates = df.duplicated(subset=self.columns, keep=False)
        dup_count = duplicates.sum()
        
        if dup_count > 0:
            dup_indices = df[duplicates].index.tolist()
            return ValidationResult(
                status=ValidationStatus.FAIL,
                message=f"Found {dup_count} duplicate rows",
                level=self.level,
                details={"columns": self.columns},
                row_indices=dup_indices
            )
        
        return ValidationResult(
            status=ValidationStatus.PASS,
            message="All rows are unique"
        )


class DataTypeRule(ValidationRule):
    """数据类型验证规则"""
    
    def __init__(
        self,
        column: str,
        expected_type: type,
        level: ValidationLevel = ValidationLevel.WARNING
    ):
        super().__init__(
            name="data_type",
            description=f"Column '{column}' should be {expected_type.__name__}",
            level=level
        )
        self.column = column
        self.expected_type = expected_type
    
    def validate(self, df: pd.DataFrame) -> ValidationResult:
        if self.column not in df.columns:
            return ValidationResult(
                status=ValidationStatus.FAIL,
                message=f"Column '{self.column}' not found",
                level=self.level
            )
        
        series = df[self.column]
        
        # 检查类型
        if self.expected_type == int:
            invalid = ~series.apply(lambda x: isinstance(x, (int, np.integer)) or pd.isna(x))
        elif self.expected_type == float:
            invalid = ~series.apply(lambda x: isinstance(x, (int, float, np.number)) or pd.isna(x))
        elif self.expected_type == str:
            invalid = ~series.apply(lambda x: isinstance(x, str) or pd.isna(x))
        else:
            return ValidationResult(
                status=ValidationStatus.PASS,
                message=f"Type check skipped for {self.expected_type}"
            )
        
        invalid_count = invalid.sum()
        
        if invalid_count > 0:
            return ValidationResult(
                status=ValidationStatus.FAIL,
                message=f"{invalid_count} values are not {self.expected_type.__name__}",
                level=self.level,
                details={"column": self.column, "expected": self.expected_type.__name__}
            )
        
        return ValidationResult(
            status=ValidationStatus.PASS,
            message=f"All values in '{self.column}' are {self.expected_type.__name__}"
        )


class CustomRule(ValidationRule):
    """自定义验证规则"""
    
    def __init__(
        self,
        name: str,
        validate_func: Callable[[pd.DataFrame], bool],
        message: str = "Custom validation failed",
        level: ValidationLevel = ValidationLevel.ERROR
    ):
        super().__init__(
            name=name,
            description=message,
            level=level
        )
        self.validate_func = validate_func
        self.message = message
    
    def validate(self, df: pd.DataFrame) -> ValidationResult:
        try:
            result = self.validate_func(df)
            
            if result:
                return ValidationResult(
                    status=ValidationStatus.PASS,
                    message="Custom validation passed"
                )
            else:
                return ValidationResult(
                    status=ValidationStatus.FAIL,
                    message=self.message,
                    level=self.level
                )
        except Exception as e:
            return ValidationResult(
                status=ValidationStatus.FAIL,
                message=f"Custom validation error: {e}",
                level=self.level,
                details={"error": str(e)}
            )


class DataValidator:
    """
    数据验证器
    
    使用示例:
    ```python
    validator = DataValidator()
    validator.add_rule(NotNullRule(['trade_date', 'stock_code']))
    validator.add_rule(RangeRule('close_price', min_val=0))
    validator.add_rule(UniqueRule(['trade_date', 'stock_code']))
    
    result = validator.validate(df)
    if result.is_failed():
        print(f"Validation failed: {result.message}")
    ```
    """
    
    def __init__(self, stop_on_first_error: bool = False):
        """
        Args:
            stop_on_first_error: 是否在第一个错误后停止
        """
        self._rules: List[ValidationRule] = []
        self.stop_on_first_error = stop_on_first_error
    
    def add_rule(self, rule: ValidationRule):
        """添加验证规则"""
        self._rules.append(rule)
    
    def remove_rule(self, name: str):
        """移除验证规则"""
        self._rules = [r for r in self._rules if r.name != name]
    
    def clear_rules(self):
        """清空所有规则"""
        self._rules = []
    
    def validate(self, df: pd.DataFrame) -> ValidationResult:
        """
        验证数据
        
        Args:
            df: DataFrame
            
        Returns:
            验证结果
        """
        if df.empty:
            return ValidationResult(
                status=ValidationStatus.WARNING,
                message="Empty DataFrame",
                level=ValidationLevel.WARNING
            )
        
        all_results = []
        all_indices = []
        
        for rule in self._rules:
            result = rule.validate(df)
            all_results.append(result)
            
            if result.row_indices:
                all_indices.extend(result.row_indices)
            
            # 如果是错误级别且失败，根据配置决定是否继续
            if result.is_failed() and rule.level == ValidationLevel.ERROR:
                if self.stop_on_first_error:
                    logger.warning(f"Stopping at first error: {result.message}")
                    break
        
        # 汇总结果
        failed_results = [r for r in all_results if r.is_failed()]
        warning_results = [r for r in all_results if r.is_warning()]
        
        if failed_results:
            messages = [r.message for r in failed_results]
            return ValidationResult(
                status=ValidationStatus.FAIL,
                message="Validation failed: " + "; ".join(messages),
                level=ValidationLevel.ERROR,
                details={
                    "rule_results": [r.to_dict() for r in all_results]
                },
                row_indices=list(set(all_indices))
            )
        
        if warning_results:
            messages = [r.message for r in warning_results]
            return ValidationResult(
                status=ValidationStatus.WARNING,
                message="Validation warnings: " + "; ".join(messages),
                level=ValidationLevel.WARNING,
                details={
                    "rule_results": [r.to_dict() for r in all_results]
                }
            )
        
        return ValidationResult(
            status=ValidationStatus.PASS,
            message="All validations passed",
            details={
                "rules_count": len(self._rules),
                "row_count": len(df)
            }
        )
    
    def validate_batch(
        self, 
        df_list: List[pd.DataFrame],
        names: Optional[List[str]] = None
    ) -> List[ValidationResult]:
        """
        批量验证多个 DataFrame
        
        Args:
            df_list: DataFrame 列表
            names: 名称列表（可选）
            
        Returns:
            验证结果列表
        """
        results = []
        
        for i, df in enumerate(df_list):
            name = names[i] if names and i < len(names) else f"DataFrame_{i}"
            result = self.validate(df)
            result.details["name"] = name
            results.append(result)
        
        return results


# ============================================================================
# 预定义的验证器模板
# ============================================================================

class DailyBarValidator(DataValidator):
    """日线行情数据验证器"""
    
    def __init__(self):
        super().__init__(stop_on_first_error=False)
        
        # 添加默认规则
        self.add_rule(NotNullRule(
            columns=['trade_date', 'stock_code', 'close_price'],
            level=ValidationLevel.ERROR
        ))
        
        self.add_rule(RangeRule(
            column='open_price',
            min_val=0,
            level=ValidationLevel.ERROR
        ))
        
        self.add_rule(RangeRule(
            column='high_price',
            min_val=0,
            level=ValidationLevel.ERROR
        ))
        
        self.add_rule(RangeRule(
            column='low_price',
            min_val=0,
            level=ValidationLevel.ERROR
        ))
        
        self.add_rule(RangeRule(
            column='close_price',
            min_val=0,
            level=ValidationLevel.ERROR
        ))
        
        # high >= low
        self.add_rule(CustomRule(
            name="high_low_check",
            validate_func=lambda df: (df['high_price'] >= df['low_price']).all(),
            message="high_price must be >= low_price",
            level=ValidationLevel.ERROR
        ))
        
        # 唯一性检查
        self.add_rule(UniqueRule(
            columns=['trade_date', 'stock_code'],
            level=ValidationLevel.ERROR
        ))


class FinancialIndicatorValidator(DataValidator):
    """财务指标数据验证器"""
    
    def __init__(self):
        super().__init__(stop_on_first_error=False)
        
        self.add_rule(NotNullRule(
            columns=['stock_code', 'end_date'],
            level=ValidationLevel.ERROR
        ))
        
        self.add_rule(RangeRule(
            column='roe',
            min_val=-100,
            max_val=100,
            level=ValidationLevel.WARNING
        ))
        
        self.add_rule(RangeRule(
            column='netprofit_margin',
            min_val=-100,
            max_val=100,
            level=ValidationLevel.WARNING
        ))
