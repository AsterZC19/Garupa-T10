from flask import Blueprint, jsonify
from services.statistics import calculate_hourly_stats

statistics_bp = Blueprint('statistics_bp', __name__)

@statistics_bp.route('/<event_id>/hourly_stats', methods=['GET'])
def get_hourly_stats(event_id):
    """Return hourly statistics for event_id."""
    stats = calculate_hourly_stats(event_id)
    return jsonify(stats)
