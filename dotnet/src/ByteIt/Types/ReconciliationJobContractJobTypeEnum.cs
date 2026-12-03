using ByteIt.Core;
using global::System.Text.Json;
using global::System.Text.Json.Serialization;

namespace ByteIt;

[JsonConverter(
    typeof(ReconciliationJobContractJobTypeEnum.ReconciliationJobContractJobTypeEnumSerializer)
)]
[Serializable]
public readonly record struct ReconciliationJobContractJobTypeEnum : IStringEnum
{
    public static readonly ReconciliationJobContractJobTypeEnum Reconciliation = new(
        Values.Reconciliation
    );

    public ReconciliationJobContractJobTypeEnum(string value)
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
    public static ReconciliationJobContractJobTypeEnum FromCustom(string value)
    {
        return new ReconciliationJobContractJobTypeEnum(value);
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

    public static bool operator ==(ReconciliationJobContractJobTypeEnum value1, string value2) =>
        value1.Value.Equals(value2);

    public static bool operator !=(ReconciliationJobContractJobTypeEnum value1, string value2) =>
        !value1.Value.Equals(value2);

    public static explicit operator string(ReconciliationJobContractJobTypeEnum value) =>
        value.Value;

    public static explicit operator ReconciliationJobContractJobTypeEnum(string value) =>
        new(value);

    internal class ReconciliationJobContractJobTypeEnumSerializer
        : JsonConverter<ReconciliationJobContractJobTypeEnum>
    {
        public override ReconciliationJobContractJobTypeEnum Read(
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
            return new ReconciliationJobContractJobTypeEnum(stringValue);
        }

        public override void Write(
            Utf8JsonWriter writer,
            ReconciliationJobContractJobTypeEnum value,
            JsonSerializerOptions options
        )
        {
            writer.WriteStringValue(value.Value);
        }

        public override ReconciliationJobContractJobTypeEnum ReadAsPropertyName(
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
            return new ReconciliationJobContractJobTypeEnum(stringValue);
        }

        public override void WriteAsPropertyName(
            Utf8JsonWriter writer,
            ReconciliationJobContractJobTypeEnum value,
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
        public const string Reconciliation = "reconciliation";
    }
}
