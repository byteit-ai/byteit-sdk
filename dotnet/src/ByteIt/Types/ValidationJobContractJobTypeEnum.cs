using ByteIt.Core;
using global::System.Text.Json;
using global::System.Text.Json.Serialization;

namespace ByteIt;

[JsonConverter(typeof(ValidationJobContractJobTypeEnum.ValidationJobContractJobTypeEnumSerializer))]
[Serializable]
public readonly record struct ValidationJobContractJobTypeEnum : IStringEnum
{
    public static readonly ValidationJobContractJobTypeEnum Validation = new(Values.Validation);

    public ValidationJobContractJobTypeEnum(string value)
    {
        Value = value;
    }

    /// <summary>
    /// The string value of the enum.
    /// </summary>
    public string Value { get; }

    /// <summary>
    /// Create a string enum with the given value.
    /// </summary>
    public static ValidationJobContractJobTypeEnum FromCustom(string value)
    {
        return new ValidationJobContractJobTypeEnum(value);
    }

    public bool Equals(string? other)
    {
        return Value.Equals(other);
    }

    /// <summary>
    /// Returns the string value of the enum.
    /// </summary>
    public override string ToString()
    {
        return Value;
    }

    public static bool operator ==(ValidationJobContractJobTypeEnum value1, string value2) =>
        value1.Value.Equals(value2);

    public static bool operator !=(ValidationJobContractJobTypeEnum value1, string value2) =>
        !value1.Value.Equals(value2);

    public static explicit operator string(ValidationJobContractJobTypeEnum value) => value.Value;

    public static explicit operator ValidationJobContractJobTypeEnum(string value) => new(value);

    internal class ValidationJobContractJobTypeEnumSerializer
        : JsonConverter<ValidationJobContractJobTypeEnum>
    {
        public override ValidationJobContractJobTypeEnum Read(
            ref Utf8JsonReader reader,
            Type typeToConvert,
            JsonSerializerOptions options
        )
        {
            var stringValue =
                reader.GetString()
                ?? throw new global::System.Exception(
                    "The JSON value could not be read as a string."
                );
            return new ValidationJobContractJobTypeEnum(stringValue);
        }

        public override void Write(
            Utf8JsonWriter writer,
            ValidationJobContractJobTypeEnum value,
            JsonSerializerOptions options
        )
        {
            writer.WriteStringValue(value.Value);
        }

        public override ValidationJobContractJobTypeEnum ReadAsPropertyName(
            ref Utf8JsonReader reader,
            Type typeToConvert,
            JsonSerializerOptions options
        )
        {
            var stringValue =
                reader.GetString()
                ?? throw new global::System.Exception(
                    "The JSON property name could not be read as a string."
                );
            return new ValidationJobContractJobTypeEnum(stringValue);
        }

        public override void WriteAsPropertyName(
            Utf8JsonWriter writer,
            ValidationJobContractJobTypeEnum value,
            JsonSerializerOptions options
        )
        {
            writer.WritePropertyName(value.Value);
        }
    }

    /// <summary>
    /// Constant strings for enum values
    /// </summary>
    [Serializable]
    public static class Values
    {
        public const string Validation = "validation";
    }
}
